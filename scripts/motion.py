"""Artwork reveals and paths attached to moving objects."""

from math import atan2, cos, floor, hypot, pi, sin, tau

from PIL import Image, ImageChops, ImageColor, ImageDraw

from art import color, place, sample, transform_point


def reveal_asset(asset, effect, progress):
    image,offset = asset
    if not effect or progress>=1:
        return asset
    w,h = image.size
    mask = Image.new("L",(w,h))
    draw = ImageDraw.Draw(mask)
    mode = effect["type"]
    if mode=="iris":
        x,y = effect.get("center",[.5,.5])
        cx,cy = x*(w-1),y*(h-1)
        radius = max(hypot(cx-i,cy-j) for i in (0,w-1) for j in (0,h-1))*progress
        draw.ellipse((cx-radius,cy-radius,cx+radius,cy+radius),fill=255)
    else:
        horizontal = mode in {"left","right"}
        extent = max(1,round((w if horizontal else h)*progress))
        boxes = {"left":(0,0,extent-1,h-1),"right":(w-extent,0,w-1,h-1),
                 "up":(0,h-extent,w-1,h-1),"down":(0,0,w-1,extent-1)}
        draw.rectangle(boxes[mode],fill=255)
    result = image.copy()
    result.putalpha(ImageChops.multiply(image.getchannel("A"),mask))
    return result,offset


def anchor_position(anchor, anchors, scale):
    if isinstance(anchor,list):
        return tuple(v*scale for v in anchor)
    layer,asset,state = anchors[anchor["layer"]]
    return transform_point(layer,asset,state,tuple(v*scale for v in anchor["at"]),scale)


def segments(points,progress):
    triples = [(a,b,hypot(b[0]-a[0],b[1]-a[1])) for a,b in zip(points,points[1:])]
    budget = progress*sum(length for _,_,length in triples)
    for a,b,length in triples:
        if length<.01:
            continue
        if budget<=0:
            break
        amount = min(1,budget/length)
        end = (a[0]+(b[0]-a[0])*amount,a[1]+(b[1]-a[1])*amount)
        yield a,end,length*amount
        budget -= length



def angle_points(points,radius):
    (x1,y1),(vx,vy),(x2,y2) = points
    begin = atan2(y1-vy,x1-vx)
    finish = atan2(y2-vy,x2-vx)
    turn = (finish-begin+pi)%tau-pi
    return [(vx+radius*cos(begin+turn*i/24),vy+radius*sin(begin+turn*i/24))
            for i in range(25)]

def draw_trace(canvas,trace,state,anchors,scale,palette):
    points = [anchor_position(anchor,anchors,scale) for anchor in trace["points"]]
    vertex = None
    if "arc_radius" in trace:
        vertex = points[1]
        points = angle_points(points,trace["arc_radius"]*scale)
    opacity = state["opacity"]
    size = max(1,round(trace.get("width",2)*scale))
    fill = color(trace.get("stroke","clay"),palette=palette)
    if opacity<1:
        # RGBA drawing blends into the RGB artwork without changing its background.
        fill = (*ImageColor.getrgb(fill),round(255*opacity))
    d = ImageDraw.Draw(canvas,"RGBA")
    clipped = list(segments(points,state["progress"]))
    if vertex is not None and "fill" in trace and clipped:
        tint = color(trace["fill"],palette=palette)
        d.polygon([vertex,clipped[0][0],*(b for _,b,_ in clipped)],
                  fill=(*ImageColor.getrgb(tint),round(110*opacity)))
    dash = trace.get("dash")
    gap = dash*scale if dash else 0
    last = None
    step = 0
    for a,b,length in clipped:
        delta = ((b[0]-a[0])/length,(b[1]-a[1])/length)
        if not gap:
            d.line([a,b],fill=fill,width=size)
        else:
            dash_number = floor(step/(2*gap))
            while dash_number*2*gap<step+length:
                start = max(0,dash_number*2*gap-step)
                stop = min(length,dash_number*2*gap+gap-step)
                if stop>start:
                    d.line([(a[0]+delta[0]*start,a[1]+delta[1]*start),
                            (a[0]+delta[0]*stop,a[1]+delta[1]*stop)],fill=fill,width=size)
                dash_number += 1
            step += length
        last = b,delta
    if last and trace.get("arrow"):
        (x,y),(dx,dy) = last
        arrow = 8*scale
        d.polygon([(x,y),(x-dx*arrow+dy*arrow*.55,y-dy*arrow-dx*arrow*.55),
                   (x-dx*arrow-dy*arrow*.55,y-dy*arrow+dx*arrow*.55)],fill=fill)


def compose(canvas,layers,position,scale,palette):
    entries = [(layer,asset,sample(keys,position)) for layer,asset,keys in layers]
    anchors = {layer["id"]:(layer,asset,state) for layer,asset,state in entries if "id" in layer}
    for layer,asset,state in entries:
        if state["opacity"]<=0 or state["progress"]<=0:
            continue
        if "trace" in layer:
            draw_trace(canvas,layer["trace"],state,anchors,scale,palette)
        else:
            place(canvas,layer,reveal_asset(asset,layer.get("reveal"),state["progress"]),state,scale)
