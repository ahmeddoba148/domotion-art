"""Validate a storyboard and compile scene, word and animation timing."""
from bisect import bisect_right
from copy import deepcopy
from difflib import SequenceMatcher
from math import isfinite
import re
import unicodedata

from art import ACTORS, PALETTE, SHAPES

FPS = 30
STATE = {"dx":0, "dy":0, "scale":1, "angle":0, "opacity":1, "progress":1}
SOUNDS = {"tap", "pop", "whoosh", "chime"}
BRAND_POSITIONS = {"top-left", "top-right", "bottom-left", "bottom-right"}
HEX_COLOR = re.compile(r"#[0-9A-Fa-f]{6}")


def require(test, message):
    if not test:
        raise ValueError(message)


def numeric(value):
    return isinstance(value,(int,float)) and not isinstance(value,bool) and isfinite(value)


def words(scene):
    return scene["line"].split()


def check_tuple(value, length):
    return isinstance(value,(list,tuple)) and len(value)==length and all(numeric(n) for n in value)


def validate_shape(item, where):
    require(isinstance(item,dict) and item.get("shape") in SHAPES,f"{where}: unknown drawing primitive")
    kind = item["shape"]
    if kind in {"rect","ellipse","arc"}:
        box = item.get("box")
        require(check_tuple(box,4) and box[0]<box[2] and box[1]<box[3],
                f"{where}: {kind} needs box [left,top,right,bottom] with positive area")
    if kind in {"line","polygon"}:
        points = item.get("points")
        require(isinstance(points,list) and len(points)>=(2 if kind=="line" else 3)
                and all(check_tuple(point,2) for point in points),f"{where}: invalid {kind} points")
    if kind=="text":
        require(check_tuple(item.get("at"),2) and isinstance(item.get("value"),str),
                f"{where}: text needs at [x,y] and a string value")
        require(numeric(item.get("size",17)) and 1 <= item.get("size",17) <= 150,
                f"{where}: invalid font size")
    for name in ("fill","stroke"):
        require(item.get(name) is None or isinstance(item[name],str),f"{where}: {name} must be a color")



def validate_brand(brand):
    require(isinstance(brand,dict),"Branding must be a JSON object")
    require(not set(brand)-{"name","logo","position","palette"},"Unknown branding field")
    name = brand.get("name","")
    require(isinstance(name,str) and len(name)<=48 and "\n" not in name and "\r" not in name,
            "Brand name must be a single line of up to 48 characters")
    logo = brand.get("logo")
    require(logo is None or isinstance(logo,str) and bool(logo.strip()),
            "Brand logo must be a path to a local image")
    position = brand.get("position","top-right")
    require(isinstance(position,str) and position in BRAND_POSITIONS,"Unknown brand position")
    palette = brand.get("palette",{})
    require(isinstance(palette,dict) and not set(palette)-set(PALETTE),
            "Brand palette keys must be built-in palette roles")
    require(all(isinstance(value,str) and HEX_COLOR.fullmatch(value) for value in palette.values()),
            "Brand palette values must be #RRGGBB colors")
    return brand


def validate_trace(trace,where,ids):
    require(isinstance(trace,dict),f"{where}: trace needs a configuration object")
    points = trace.get("points")
    require(isinstance(points,list) and len(points)>=2,f"{where}: trace needs at least two points")
    for point in points:
        if isinstance(point,dict):
            require(isinstance(point.get("layer"),str) and point["layer"] in ids and
                    check_tuple(point.get("at"),2),f"{where}: trace anchor must reference an artwork layer")
        else:
            require(check_tuple(point,2),f"{where}: trace points must be [x,y] or artwork anchors")
    require(numeric(trace.get("width",2)) and 0<trace.get("width",2)<=20,f"{where}: invalid trace width")
    if "arc_radius" in trace:
        radius = trace["arc_radius"]
        require(len(points)==3 and numeric(radius) and 1<=radius<=260,
                f"{where}: angle arc needs [first ray endpoint, vertex, last endpoint] and a radius")
    if "fill" in trace:
        require("arc_radius" in trace and isinstance(trace["fill"],str),
                f"{where}: fill is allowed on a traced angle arc")
    if "dash" in trace:
        require(numeric(trace["dash"]) and 1<=trace["dash"]<=60,f"{where}: invalid dash length")


def artwork_ids(layers,where):
    ids = set()
    for layer in layers:
        require(isinstance(layer,dict),f"{where}: expected a layer object")
        if "id" in layer:
            name = layer["id"]
            require("trace" not in layer and isinstance(name,str) and name and name not in ids,
                    f"{where}: artwork ids must be distinct nonempty strings")
            ids.add(name)
    return ids


def validate(plan):
    require(isinstance(plan,dict) and plan.get("version")==1,"Storyboard version must be 1")
    require(isinstance(plan.get("title"),str) and plan["title"].strip(),"Provide a title")
    scenes = plan.get("scenes")
    require(isinstance(scenes,list) and 3 <= len(scenes) <= 30,"Provide 3–30 scenes")
    require(isinstance(plan.get("byline",""),str),"Byline must be text")
    if "branding" in plan:
        validate_brand(plan["branding"])
    for index, scene in enumerate(scenes,1):
        where = f"Scene {index}"
        require(isinstance(scene,dict),f"{where}: expected an object")
        require(numeric(scene.get("seconds")) and 1 <= scene["seconds"] <= 30,
                f"{where}: seconds must be 1–30")
        require(isinstance(scene.get("line"),str) and bool(words(scene)),f"{where}: line is empty")
        require(isinstance(scene.get("label",""),str),f"{where}: label must be text")
        require(scene.get("layout","body") in {"hook","body","recap"} and
                (index != 1 or scene.get("layout")=="hook") and
                (index != len(scenes) or scene.get("layout")=="recap"),
                f"{where}: start with hook and end with recap")
        require(scene.get("transition","dissolve") in {"cut","dissolve"},f"{where}: unknown transition")
        caption_groups = scene.get("caption_groups")
        if caption_groups is not None:
            require(isinstance(caption_groups,list) and bool(caption_groups) and
                    all(isinstance(n,int) and 1<=n<=10 for n in caption_groups) and
                    sum(caption_groups)==len(words(scene)),
                    f"{where}: caption_groups must give the word counts for every caption")
        for cue in scene.get("sfx",[]):
            require(cue.get("type") in SOUNDS and numeric(cue.get("p")) and
                    0 <= cue["p"] < 1,f"{where}: invalid sound cue")
        for value in scene.get("accents",[]):
            require(isinstance(value,int) and 0 <= value < len(words(scene)),
                    f"{where}: accent indexes a missing word")
        timings = scene.get("word_times")
        if timings is not None:
            require(len(timings)==len(words(scene)),f"{where}: every word needs a timing")
            previous = -1
            for start,end in timings:
                require(numeric(start) and numeric(end) and previous <= start < end <= scene["seconds"]+.001,
                        f"{where}: invalid word timing")
                previous = end - .00001
        layers = scene.get("layers")
        require(isinstance(layers,list) and 1 <= len(layers) <= 36,f"{where}: provide 1–36 art layers")
        ids = artwork_ids(layers,where)
        for layer_no,layer in enumerate(layers,1):
            layer_where = f"{where}, layer {layer_no}"
            if "trace" in layer:
                validate_trace(layer["trace"],layer_where,ids)
                require(not any(k in layer for k in ("kind","items","reveal")),
                        f"{layer_where}: trace must be a distinct layer")
            else:
                require(layer.get("kind") in ACTORS or bool(layer.get("items")),
                        f"{layer_where}: choose an actor, artwork items or a trace")
            if "reveal" in layer:
                reveal = layer["reveal"]
                require(isinstance(reveal,dict) and reveal.get("type") in {"iris","left","right","up","down"},
                        f"{layer_where}: unknown reveal type")
                center = reveal.get("center",[.5,.5])
                require(check_tuple(center,2) and all(0<=v<=1 for v in center),
                        f"{layer_where}: iris center must be normalized")
            items = layer.get("items",[])
            require(isinstance(items,list),f"{layer_where}: items must be an array")
            require(all(numeric(layer.get(axis,0)) for axis in ("x","y")),
                    f"{layer_where}: x and y must be numbers")
            if "origin" in layer:
                require(check_tuple(layer["origin"],2),f"{layer_where}: origin must be [x,y]")
            for shape_no,item in enumerate(items,1):
                validate_shape(item,f"{layer_where}, shape {shape_no}")
            sequence = layer.get("keys",[])
            previous = -1
            for key in sequence:
                p = key.get("p")
                require(numeric(p) and previous < p <= 1 and p >= 0,
                        f"{where}: motion keys must be sorted and between 0 and 1")
                previous = p
                for field in STATE:
                    if field in key:
                        require(numeric(key[field]),f"{where}: invalid motion value {field}")
                require(.1 <= key.get("scale",1) <= 4 and 0 <= key.get("opacity",1) <= 1 and
                        0 <= key.get("progress",1) <= 1,
                        f"{where}: invalid scale or opacity")
                require(key.get("ease","smooth") in {"smooth","linear"},f"{where}: unknown easing")
                if "word" in key:
                    require(isinstance(key["word"],int) and 0 <= key["word"] < len(words(scene)),
                            f"{where}: motion anchor indexes a missing word")
    require(sum(scene["seconds"] for scene in scenes) <= 180,"Maximum reel length is 180s")
    return plan


def estimate(scene):
    duration = scene["seconds"]
    tokens = words(scene)
    weights = [max(1,len(normalize(w)))**.48 + (.9 if w.endswith(("؟","،",".","!")) else 0)
               for w in tokens]
    room = max(.1,duration-.3)
    offset = .08
    result = []
    for weight in weights:
        end = offset+room*weight/sum(weights)
        result.append([offset,end])
        offset = end
    return result


def timed_scenes(plan):
    offset = 0
    for scene in plan["scenes"]:
        frames = max(1,round(scene["seconds"]*FPS))
        timings = scene["word_times"] if "word_times" in scene else estimate(scene)
        yield scene,offset,frames,timings
        offset += frames


def captions(scene):
    words_to_group = words(scene)
    groups = []
    first = 0
    if "caption_groups" in scene:
        for count in scene["caption_groups"]:
            groups.append((first,first+count))
            first += count
        return groups
    width = 0
    for i, token in enumerate(words_to_group):
        if i>first and len(words_to_group)-i>1 and (i-first>=7 or width+len(token)>37):
            groups.append((first,i))
            first,width = i,0
        width += len(token)+1
    groups.append((first,len(words_to_group)))
    return groups


def keys_for(layer,timings,duration):
    state = dict(STATE)
    keys = []
    for key in layer.get("keys",[]):
        state.update({field:key[field] for field in STATE if field in key})
        position = timings[key["word"]][0]/duration if "word" in key else key["p"]
        keys.append({"p":max(0,min(1,position)), "state":dict(state),
                     "ease":key.get("ease","smooth")})
    keys.sort(key=lambda key:key["p"])
    unique = {key["p"]:key for key in keys}
    if 0 not in unique:
        unique[0] = {"p":0,"state":dict(STATE)}
    return [unique[pos] for pos in sorted(unique)]


def normalize(value):
    value = unicodedata.normalize("NFKC", value).lower()
    value = value.translate(str.maketrans("أإآٱىؤئة","اااايويه"))
    return "".join(c for c in value if c.isalnum())


def reconcile(plan, transcript_words, audio_seconds):
    """Map observed word timings onto the plan, retaining its original Arabic copy."""
    expected = [normalize(token) for scene in plan["scenes"] for token in words(scene)]
    observed = [(normalize(row["word"]),float(row["start"]),float(row["end"]))
                for row in transcript_words if normalize(row["word"])]
    require(bool(observed),"Word alignment found no speech")
    require(all(0 <= start < end <= audio_seconds+.15 for _,start,end in observed),
            "Speech timestamps must fit inside the supplied audio")
    require(all(next_row[1] >= row[1] for row,next_row in zip(observed,observed[1:])),
            "Speech timestamps must be chronological")
    observed_tokens = [row[0] for row in observed]
    matcher = SequenceMatcher(None,expected,observed_tokens,autojunk=False)
    positions = {}
    for a,b,n in matcher.get_matching_blocks():
        for i in range(n):
            positions[a+i] = [observed[b+i][1],observed[b+i][2]]
    fraction = len(positions)/len(expected)
    require(fraction >= .75,
            f"Only {fraction:.0%} of script words matched. Supply a recording of the same script or exact word timestamps.")
    starts = sorted(positions)
    for i in range(len(expected)):
        if i in positions:
            continue
        pivot = bisect_right(starts,i)
        left = starts[pivot-1] if pivot else -1
        right = starts[pivot] if pivot<len(starts) else len(expected)
        lower = positions[left][1] if left>=0 else 0
        upper = positions[right][0] if right<len(expected) else audio_seconds
        require(upper-lower > .025*(right-left-1),
                "Speech timestamps leave insufficient time for an unmatched phrase")
        step = (upper-lower)/(right-left-1)
        positions[i]=[lower+(i-left-1)*step, lower+(i-left)*step]
    for i in range(len(expected)):
        begin,end = positions[i]
        if i+1<len(expected):
            end = min(end,positions[i+1][0])
        else:
            end = min(end,audio_seconds)
        require(end>begin,"Speech timestamps overlap ambiguously")
        positions[i]=[begin,end]
    revised = deepcopy(plan)
    word_index, begin = 0,0
    for index,scene in enumerate(revised["scenes"]):
        line_length = len(words(scene))
        stop = word_index+line_length
        if index+1==len(revised["scenes"]):
            finish = max(audio_seconds+.12,positions[stop-1][1]+.12)
        else:
            after = positions[stop][0]
            before = positions[stop-1][1]
            finish = max(before,(after+before)/2)
        # Fall on a video frame edge without cutting out a boundary word.
        rounded_finish = round(finish*FPS)/FPS
        require(rounded_finish-begin >= 1,"A complete spoken scene fits into less than one second")
        require(rounded_finish-begin <= 30,"A complete spoken scene exceeds 30 seconds")
        scene["seconds"] = round(rounded_finish-begin,6)
        scene["word_times"] = [[round(max(0,start-begin),6),
                                round(min(rounded_finish-begin,end-begin),6)]
                               for start,end in (positions[j] for j in range(word_index,stop))]
        begin,word_index = rounded_finish,stop
    revised["alignment"] = {"matched_fraction":round(fraction,4),
                            "interpolated_words":len(expected)-len(starts)}
    return validate(revised)
