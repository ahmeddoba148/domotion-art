"""Illustrate and animate original flat artwork using coordinates on a 540×960 page."""
from functools import lru_cache
from itertools import groupby
from math import cos, radians, sin
from pathlib import Path
from unicodedata import bidirectional

from PIL import Image, ImageDraw, ImageFont

W, H = 540, 960
FONT_DIR = Path(__file__).resolve().parents[1] / "assets"
PALETTE = {
    "ink": "#262926", "muted": "#66695a", "paper": "#eee7cc", "line": "#bbb496",
    "grid": "#e9e1c4", "clay": "#a7422b", "rose": "#d4866f", "olive": "#61704a",
    "blue": "#42627b", "sky": "#adccd5", "navy": "#283849", "sand": "#d2b484",
    "light": "#f8f1dd", "skin": "#dca380", "gold": "#e2b94c", "night": "#262d38",
}
SHAPES = {"rect", "ellipse", "line", "polygon", "arc", "text"}
ACTORS = {"person", "phone", "car", "chair", "door", "clock", "lamp", "window", "bed"}


def color(value, default="ink", palette=PALETTE):
    value = value or default
    return palette.get(value,value)


@lru_cache(maxsize=96)
def font(size, bold, fallback=False):
    if fallback:
        variant = "-Bold" if bold else ""
        return ImageFont.truetype(str(FONT_DIR / f"DejaVuSans-Fallback{variant}.ttf"),size)
    kind = "Bold" if bold else "Regular"
    return ImageFont.truetype(str(FONT_DIR / f"NotoSansArabic-{kind}.ttf"), size)


def has_arabic(content):
    return any("\u0600" <= char <= "\u08ff" for char in content)


def label_font(content, size, bold):
    fallback = not has_arabic(content) or any(c.isascii() and c.isalpha() for c in content)
    return font(size,bold,fallback)


def text(draw, xy, content, size, fill="ink", bold=False, anchor="mt", palette=PALETTE):
    draw.text(xy, content, font=label_font(content,size,bold), fill=color(fill,palette=palette), anchor=anchor,
              direction="rtl" if has_arabic(content) else "ltr")


def caption_direction(word):
    directions = {bidirectional(letter) for letter in word}
    return "ltr" if directions & {"L","EN","AN"} and not directions & {"R","AL"} else "rtl"


def caption_layout(words,baseline,size,scale):
    """Place every word on a shared baseline before the caption is revealed."""
    limit = round(456*scale)
    pixels = round(size*scale)
    while True:
        gap = round(pixels*.26)
        measured = []
        for index,word in enumerate(words):
            face = label_font(word,pixels,True)
            direction = caption_direction(word)
            left,_,right,_ = face.getbbox(word,anchor="rs",direction=direction)
            measured.append((index,word,face,direction,left,right))

        def width(row):
            return sum(right-left for _,_,_,_,left,right in row) + gap*(len(row)-1)

        if width(measured)<=limit:
            rows = [measured]
            break
        splits = [(measured[:i],measured[i:]) for i in range(1,len(measured))]
        fits = [pair for pair in splits if max(map(width,pair))<=limit]
        if fits:
            rows = min(fits,key=lambda pair:(min(map(len,pair))==1,abs(width(pair[0])-width(pair[1]))))
            break
        pixels -= 1
        if pixels==0:
            raise ValueError("Caption is too long to fit. Split it into shorter phrases.")

    placed = []
    for line_index,row in enumerate(rows):
        right_edge = W*scale/2 + width(row)/2
        y = round(baseline*scale) + line_index*round(size*scale*1.4)
        for direction,group in groupby(row,key=lambda item:item[3]):
            run = list(group)
            if direction=="ltr":
                run.reverse()
            for index,word,face,direction,left,right in run:
                placed.append((index,word,face,direction,(right_edge-right,y)))
                right_edge -= (right-left)+gap
    return placed


def draw_caption(draw,layout,active,accents,progressive,palette):
    for index,word,face,direction,xy in layout:
        if not progressive or index<=active:
            accent = index in accents or (not progressive and index==active)
            fill = color("clay" if accent else "ink",palette=palette)
            draw.text(xy,word,font=face,fill=fill,anchor="rs",direction=direction)



def element(draw, item, scale, palette):
    kind = item["shape"]
    line_width = max(1, round(item.get("width", 2) * scale))
    fill = color(item["fill"],palette=palette) if item.get("fill") else None
    stroke = color(item["stroke"],palette=palette) if item.get("stroke") else None
    if kind in {"rect", "ellipse", "arc"}:
        box = [round(value * scale) for value in item["box"]]
    if kind == "rect":
        draw.rounded_rectangle(box, radius=round(item.get("radius", 0)*scale),
                               fill=fill, outline=stroke, width=line_width)
    elif kind == "ellipse":
        draw.ellipse(box, fill=fill, outline=stroke, width=line_width)
    elif kind == "arc":
        draw.arc(box, item.get("start", 0), item.get("end", 180),
                 fill=stroke or color("ink",palette=palette), width=line_width)
    elif kind in {"line", "polygon"}:
        points = [(round(x*scale), round(y*scale)) for x, y in item["points"]]
        if kind == "line":
            draw.line(points, fill=stroke or color("ink",palette=palette), width=line_width, joint="curve")
        else:
            draw.polygon(points, fill=fill, outline=stroke, width=line_width)
    elif kind == "text":
        x, y = (round(value*scale) for value in item["at"])
        text(draw, (x,y), item["value"], round(item.get("size", 17)*scale),
             item.get("fill", "ink"), item.get("bold", False), item.get("anchor","mt"),palette)


def rect(box, fill="paper", radius=0, stroke="ink"):
    return {"shape":"rect", "box":box, "fill":fill, "stroke":stroke, "radius":radius}


def ellipse(box, fill="paper", stroke="ink"):
    return {"shape":"ellipse", "box":box, "fill":fill, "stroke":stroke}


def line(points, stroke="ink", width=2):
    return {"shape":"line", "points":points, "stroke":stroke, "width":width}


def actor(item):
    kind = item["kind"]
    c = item.get("fill", "blue")
    if kind == "person":
        pose = item.get("pose", "stand")
        limbs = {
            "stand": ([(36,89),(34,127),(31,148)], [(63,89),(64,127),(66,148)],
                      [(45,145),(44,190),(42,226)], [(54,145),(56,190),(58,226)]),
            "point": ([(37,89),(26,119),(28,150)], [(62,89),(85,111),(114,92)],
                      [(45,145),(44,190),(42,226)], [(54,145),(56,190),(58,226)]),
            "sit": ([(36,89),(32,113),(50,130)], [(63,89),(68,110),(100,113)],
                    [(45,145),(95,153),(92,194)], [(55,145),(103,153),(106,195)]),
            "stride-left": ([(36,89),(19,108),(32,129)], [(62,89),(81,109),(70,129)],
                            [(45,145),(27,180),(17,225)],[(54,145),(69,176),(82,221)]),
            "stride-right": ([(36,89),(52,114),(49,135)], [(62,89),(45,109),(31,127)],
                             [(45,145),(70,176),(84,221)],[(54,145),(32,180),(19,225)]),
        }[pose]
        shapes = []
        for path in limbs[2:]:
            shapes.extend([line(path,"ink",14), line(path,"navy",10),
                           line([path[-1],(path[-1][0]-10,path[-1][1]+2)],"ink",8)])
        for path in limbs[:2]:
            elbow = path[:2]
            shapes.extend([line(elbow,"ink",13), line(elbow,c,10),
                           line(path[1:],"ink",8), line(path[1:],"skin",5)])
        shapes.extend([rect((36,73,64,147),c,7),rect((44,58,57,80),"skin",3),
                       ellipse((29,24,71,68),"skin"), ellipse((27,18,72,43),"ink"),
                       rect((34,34,66,55),"skin",9,None),
                       ellipse((41,44,44,47),"ink",None),ellipse((57,44,60,47),"ink",None),
                       line([(46,58),(55,58)],"clay",1)])
        return shapes
    if kind == "phone":
        return [rect((8,4,104,184),"navy",14),rect((14,16,98,166),c,7),
                rect((44,9,67,13),"muted",2,None),ellipse((52,171,60,179),"light",None)]
    if kind == "car":
        return [rect((7,50,178,98),c,14),rect((41,31,131,68),c,11),
                rect((47,36,124,54),"sky",5),line([(83,36),(83,54)]),
                ellipse((30,85,59,114),"navy"),ellipse((128,85,157,114),"navy"),
                ellipse((39,94,51,106),"sand"),ellipse((137,94,149,106),"sand"),
                rect((162,58,174,68),"gold",3),rect((12,60,21,68),"clay",3)]
    if kind == "chair":
        return [rect((11,8,28,109),c,3),rect((14,99,90,111),c,2),
                rect((20,111,29,157),c),rect((77,111,86,157),c)]
    if kind == "door":
        return [rect((5,2,109,203),"ink",0),rect((11,7,102,203),c),
                rect((19,14,94,192),"sand"),ellipse((80,104,88,112),"ink")]
    if kind == "clock":
        return [ellipse((5,5,87,87),"light"),line([(46,18),(46,46),(63,53)],"ink",3),
                ellipse((42,42,50,50),"clay",None)]
    if kind == "lamp":
        return [line([(56,0),(56,38)]),ellipse((43,57,69,81),"gold"),
                {"shape":"polygon","points":[(36,38),(74,38),(89,65),(21,65)],
                 "fill":c,"stroke":"ink"}]
    if kind == "window":
        return [rect((4,4,116,103),"sand",2),rect((11,11,109,96),c),
                line([(59,11),(59,96)]),line([(11,53),(109,53)])]
    return [rect((6,42,22,110),"sand",3),rect((17,73,220,95),c,6),
            rect((20,59,212,78),"light",4),rect((29,49,74,65),"light",5),
            rect((208,79,220,108),"sand",3)]


def sprite(layer, scale, palette):
    items = layer.get("items")
    if items is None:
        items = actor(layer)
    canvas = Image.new("RGBA",(round(W*scale),round(H*scale)))
    d = ImageDraw.Draw(canvas)
    for item in items:
        element(d,item,scale,palette)
    box = canvas.getbbox()
    if box is None:
        raise ValueError("Layer produced empty artwork")
    return canvas.crop(box), (box[0],box[1])


def page(scale,palette):
    canvas = Image.new("RGB",(round(W*scale),round(H*scale)),color("paper",palette=palette))
    d = ImageDraw.Draw(canvas)
    for x in range(41, W-30, 22):
        d.line((x*scale,25*scale,x*scale,935*scale), fill=color("grid",palette=palette),width=1)
    for y in range(41,H-30,22):
        d.line((24*scale,y*scale,516*scale,y*scale), fill=color("grid",palette=palette),width=1)
    d.rectangle((17*scale,18*scale,523*scale,942*scale),outline=color("line",palette=palette),width=1)
    return canvas


def sample(keys, time):
    if time <= keys[0]["p"]:
        return keys[0]["state"]
    for before, after in zip(keys, keys[1:]):
        if time <= after["p"]:
            a,b = before["state"],after["state"]
            weight = (time-before["p"])/(after["p"]-before["p"])
            if after.get("ease","smooth") == "smooth":
                weight = weight*weight*(3-2*weight)
            return {k:a[k]+(b[k]-a[k])*weight for k in a}
    return keys[-1]["state"]



def transform_point(layer,asset,state,point,scale):
    image,offset = asset
    center = (offset[0]+image.width/2,offset[1]+image.height/2)
    pivot = tuple(v*scale for v in layer["origin"]) if "origin" in layer else center
    cx,cy = pivot
    px,py = point
    dx,dy = (px-cx)*state["scale"],(py-cy)*state["scale"]
    angle = radians(state["angle"])
    return (cx+dx*cos(angle)-dy*sin(angle)+(layer.get("x",0)+state["dx"])*scale,
            cy+dx*sin(angle)+dy*cos(angle)+(layer.get("y",0)+state["dy"])*scale)

def place(canvas, layer, rendered, state, scale):
    if state["opacity"] <= 0:
        return
    image, offset = rendered
    original_center = (offset[0]+image.width/2,offset[1]+image.height/2)
    center_x,center_y = transform_point(layer,rendered,state,original_center,scale)
    zoom = state["scale"]
    if abs(zoom-1) > .001:
        image = image.resize((max(1,round(image.width*zoom)),max(1,round(image.height*zoom))),
                             Image.Resampling.BICUBIC)
    if state["angle"]:
        image = image.rotate(-state["angle"],Image.Resampling.BICUBIC,expand=True)
    mask = image.getchannel("A")
    if state["opacity"] < 1:
        mask = mask.point(lambda n:round(n*state["opacity"]))
    x = round(center_x-image.width/2)
    y = round(center_y-image.height/2)
    canvas.paste(image,(x,y),mask)
