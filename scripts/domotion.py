"""Render, verify or align a DOMOTION ART storyboard with local tools."""
from argparse import ArgumentParser
from array import array
from bisect import bisect_right
import json
import os
from math import exp, pi, sin
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import wave

from PIL import Image, ImageDraw, features

from art import H, PALETTE, W, caption_layout, color, draw_caption, label_font, page, sprite, text
from motion import compose
from timeline import FPS, captions, keys_for, reconcile, require, timed_scenes, validate, validate_brand, words


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path,data):
    Path(path).write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")


def probe(path):
    proc = subprocess.run(["ffprobe","-v","error","-show_streams","-show_format",
                           "-of","json",str(path)],capture_output=True,check=True,text=True)
    return json.loads(proc.stdout)


def preflight():
    require(shutil.which("ffmpeg") and shutil.which("ffprobe"),
            "Install FFmpeg with ffprobe and add both to PATH")
    require(features.check("raqm"),"Install Pillow with libraqm for shaped, right-to-left Arabic text")



def prepare_brand(plan,storyboard,brand_file=None):
    if brand_file:
        branding = validate_brand(read_json(brand_file))
        base = brand_file.resolve().parent
    elif "branding" in plan:
        branding = plan["branding"]
        base = storyboard.resolve().parent
    else:
        # Preserve explicit bylines in existing storyboards.
        branding = {"name":plan.get("byline","")}
        base = storyboard.resolve().parent
    if branding.get("logo"):
        path = base / branding["logo"]
        with Image.open(path) as original:
            require(original.format in {"PNG","WEBP","JPEG"},"Use a PNG, WebP or JPEG brand logo")
            logo = original.convert("RGBA")
    else:
        logo = None
    return branding,logo


def brand_page(scale,palette,branding,logo):
    canvas = page(scale,palette)
    name = branding.get("name","").strip()
    position = branding.get("position","top-right")
    right = position.endswith("right")
    y = round((43 if position.startswith("top") else 876)*scale)
    x = round((494 if right else 46)*scale)
    if logo is not None:
        icon = logo.copy()
        icon.thumbnail((round(79*scale),round(36*scale)),Image.Resampling.LANCZOS)
        canvas.paste(icon,(x-icon.width if right else x,y),icon)
        x += (-1 if right else 1)*(icon.width+round(9*scale))
        y += max(0,(icon.height-round(15*scale))//2)
    if name:
        draw = ImageDraw.Draw(canvas)
        size = round(15*scale)
        length = draw.textlength(name,font=label_font(name,size,True))
        if length>238*scale:
            size = max(1,int(size*238*scale/length))
        text(draw,(x,y),name,size,"ink",True,"rt" if right else "lt",palette)
    return canvas


def rebase_brand_logo(plan,source,destination):
    branding = plan.get("branding",{})
    logo = branding.get("logo")
    if logo and not Path(logo).is_absolute():
        path = (source.resolve().parent / logo).resolve()
        try:
            branding["logo"] = os.path.relpath(path,destination.resolve().parent)
        except ValueError:
            branding["logo"] = str(path)
    return plan

class Shot:
    def __init__(self,scene,frames,word_times,scale,background,palette):
        self.layers = [(layer,None if "trace" in layer else sprite(layer,scale,palette),
                        keys_for(layer,word_times,frames/FPS))
                       for layer in scene["layers"]]
        self.scene = scene
        self.palette = palette
        self.frames = frames
        self.scale = scale
        self.times = word_times
        self.starts = [start for start,_ in word_times]
        self.kind = scene.get("layout","body")
        baseline,size = (143,29) if self.kind=="hook" else (756,27)
        tokens = words(scene)
        accents = scene.get("accents",[])
        self.captions = [(first,last,caption_layout(tokens[first:last],baseline,size,scale),
                          {i-first for i in accents if first<=i<last})
                         for first,last in captions(scene)]
        self.progressive_caption = scene.get("caption","build")=="build"
        self.page = background.copy()
        self.footer = background.copy()
        d = ImageDraw.Draw(self.footer)
        rail = 674 if self.kind=="hook" else 683
        d.line((46*scale,rail*scale,494*scale,rail*scale),
               fill=color("line",palette=palette),width=max(1,round(scale)))
        label = scene.get("label","")
        if label:
            text(d,(270*scale,82*scale),label,round(15*scale),"clay",True,palette=palette)
        mask = Image.new("L",self.page.size)
        m = ImageDraw.Draw(mask)
        m.rectangle((round(32*scale),round(224*scale),round(508*scale),round(rail*scale)-10),fill=255)
        self.mask=mask

    def frame(self,index):
        position = index/max(1,self.frames-1)
        canvas = self.page.copy()
        compose(canvas,self.layers,position,self.scale,self.palette)
        result = self.footer.copy()
        result.paste(canvas,(0,0),self.mask)
        now = index/FPS
        active = bisect_right(self.starts,now)-1
        if active<0 or now>self.times[-1][1]+.38:
            return result
        first,_,layout,accents = next(group for group in self.captions if group[0]<=active<group[1])
        draw_caption(ImageDraw.Draw(result),layout,active-first,accents,
                     self.progressive_caption,self.palette)
        return result


def srt_time(value):
    ms = max(0,round(value*1000))
    return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"


def sidecars(plan,path):
    entries = []
    script = [plan["title"]]
    for i,(scene,offset,frames,timing) in enumerate(timed_scenes(plan),1):
        base = offset/FPS
        script.extend(["",f"{i:02d}  {srt_time(base)} → {srt_time(base+frames/FPS)}",scene["line"]])
        for first,last in captions(scene):
            entries.append(f"{len(entries)+1}\n{srt_time(base+timing[first][0])} --> "
                           f"{srt_time(base+timing[last-1][1])}\n"
                           + " ".join(words(scene)[first:last]))
    path.with_suffix(".srt").write_text("\n\n".join(entries)+"\n",encoding="utf-8")
    path.with_name(path.stem+"-voice-script.txt").write_text("\n".join(script)+"\n",encoding="utf-8")


def effects(plan,path):
    rate = 24000
    duration = sum(n for _,_,n,_ in timed_scenes(plan))/FPS
    pcm = array("f",[0.0])*round(duration*rate)
    notes = {"pop":(290,.105,.22),"tap":(680,.055,.15),"chime":(510,.27,.12),
             "whoosh":(98,.23,.09)}
    for scene,offset,frames,_ in timed_scenes(plan):
        for cue in scene.get("sfx",[]):
            pitch, length, gain = notes[cue["type"]]
            start = round((offset+cue["p"]*frames)/FPS*rate)
            for i in range(min(round(length*rate),len(pcm)-start)):
                t=i/rate
                envelope=min(1,i/(rate*.006))*exp(-4*t/length)
                if cue["type"]=="whoosh":
                    signal = sin(2*pi*(pitch*t+660*t*t))*sin(2*pi*31*t)
                elif cue["type"]=="chime":
                    signal=(sin(2*pi*pitch*t)+sin(2*pi*pitch*1.5*t))*.5
                else:
                    signal=sin(2*pi*pitch*t*(1-.55*t/length))
                pcm[start+i] += signal*gain*envelope
    with wave.open(str(path),"wb") as out:
        waveform=array("h",(round(max(-1,min(1,x))*32767) for x in pcm))
        if sys.byteorder!="little":
            waveform.byteswap()
        out.setparams((1,2,rate,0,"NONE","not compressed"))
        out.writeframes(waveform.tobytes())


def render(plan,output,resolution,voice=None,music=None,branding=None,logo=None):
    preflight()
    require(output.suffix.lower()==".mp4","Output path must end with .mp4")
    require(voice is None or all("word_times" in scene for scene in plan["scenes"]),
            "Align the supplied speech first to synchronize the burned-in captions and word-linked moves")
    duration = sum(frames for _,_,frames,_ in timed_scenes(plan))/FPS
    width,height = (W,H) if resolution=="preview" else (W*2,H*2)
    scale = width/W
    if branding is None:
        branding = plan.get("branding",{"name":plan.get("byline","")})
    palette = {**PALETTE,**branding.get("palette",{})}
    background = brand_page(scale,palette,branding,logo)
    output.parent.mkdir(parents=True,exist_ok=True)
    previous = None
    with TemporaryDirectory(prefix=".domotion-",dir=output.parent) as tmp:
        scratch = Path(tmp)
        video = scratch/"picture.mp4"
        encoder = ["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgb24",
                   "-s",f"{width}x{height}","-r",str(FPS),"-i","pipe:0","-an",
                   "-c:v","libx264","-preset","veryfast","-crf","17","-pix_fmt","yuv420p",
                   "-threads","3",str(video)]
        with subprocess.Popen(encoder,stdin=subprocess.PIPE,stderr=subprocess.PIPE) as proc:
            try:
                for scene,_,frames,timings in timed_scenes(plan):
                    shot = Shot(scene,frames,timings,scale,background,palette)
                    dissolve = 0 if scene.get("transition","dissolve")=="cut" or previous is None else min(8,frames-1)
                    for index in range(frames):
                        current = shot.frame(index)
                        if index<dissolve:
                            current = Image.blend(previous,current,(index+1)/(dissolve+1))
                        proc.stdin.write(current.tobytes())
                    previous = current
                proc.stdin.close()
                errors = proc.stderr.read()
                require(proc.wait()==0,errors.decode(errors="replace"))
            except BaseException:
                if proc.poll() is None:
                    proc.kill()
                proc.wait()
                raise
        fx = scratch/"effects.wav"
        effects(plan,fx)
        ready = scratch/"finished.mp4"
        args = ["ffmpeg","-y","-v","error","-i",str(video),"-i",str(fx)]
        inputs = ["[1:a]volume=1[fx]"]
        sources = ["[fx]"]
        next_input = 2
        for source,label,volume in [(voice,"voice",1),(music,"music",.18)]:
            if source:
                args += ["-i",str(source)]
                inputs.append(f"[{next_input}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={volume}[{label}]")
                sources.append(f"[{label}]")
                next_input += 1
        if len(sources)>1:
            args += ["-filter_complex",";".join(inputs+["".join(sources)+
                     f"amix=inputs={len(sources)}:duration=longest:normalize=0,alimiter=limit=0.95:latency=1,atrim=duration={duration:.9f}[mix]"]),
                     "-map","0:v:0","-map","[mix]"]
        else:
            args += ["-map","0:v:0","-map","1:a:0"]
        args += ["-c:v","copy","-c:a","aac","-b:a","160k",
                 "-movflags","+faststart",str(ready)]
        subprocess.run(args,check=True)
        verify(ready,plan,resolution)
        ready.replace(output)
    sidecars(plan,output)


def verify(path,plan=None,resolution=None):
    info = probe(path)
    video = next(s for s in info["streams"] if s["codec_type"]=="video")
    width,height = video["width"],video["height"]
    require(width*16==height*9,"Expected a 9:16 video")
    require(video["avg_frame_rate"]==f"{FPS}/1","Expected 30 frames per second")
    if resolution:
        require(width==(W if resolution=="preview" else 2*W),"Rendered at the wrong width")
    if plan:
        expected = sum(frames for _,_,frames,_ in timed_scenes(plan))
        require(int(video["nb_frames"])==expected,"Rendered frame count does not match storyboard")
    require(any(s["codec_type"]=="audio" for s in info["streams"]),"Expected an audio track")
    return {"width":width,"height":height,"frames":int(video["nb_frames"]),
            "duration":float(video["duration"]),"fps":FPS}


def recognize(voice,model):
    try:
        from faster_whisper import WhisperModel
    except ImportError as error:
        raise ValueError("Install faster-whisper for local speech recognition, or use --timestamps.") from error
    require(Path(model).is_dir(),"Pass the path to an already downloaded faster-whisper model directory")
    transcriber = WhisperModel(model,device="cpu",compute_type="int8",local_files_only=True)
    segments,_ = transcriber.transcribe(str(voice),language="ar",word_timestamps=True,vad_filter=True)
    return [{"word":word.word.strip(),"start":word.start,"end":word.end}
            for segment in segments for word in (segment.words or [])]


def main():
    parser=ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="action",required=True)
    validate_cmd=sub.add_parser("validate")
    validate_cmd.add_argument("storyboard",type=Path)
    render_cmd=sub.add_parser("render")
    render_cmd.add_argument("storyboard",type=Path)
    render_cmd.add_argument("--out",required=True,type=Path)
    render_cmd.add_argument("--resolution",choices=["preview","full"],default="full")
    render_cmd.add_argument("--voice",type=Path)
    render_cmd.add_argument("--music",type=Path)
    render_cmd.add_argument("--brand",type=Path,help="Optional reusable branding JSON file")
    align_cmd=sub.add_parser("align")
    align_cmd.add_argument("storyboard",type=Path)
    align_cmd.add_argument("--voice",required=True,type=Path)
    align_cmd.add_argument("--out",required=True,type=Path)
    timing_source=align_cmd.add_mutually_exclusive_group(required=True)
    timing_source.add_argument("--timestamps",type=Path)
    timing_source.add_argument("--model",type=Path)
    verify_cmd=sub.add_parser("verify")
    verify_cmd.add_argument("video",type=Path)
    verify_cmd.add_argument("--storyboard",type=Path)
    args=parser.parse_args()
    try:
        plan=validate(read_json(args.storyboard)) if args.storyboard else None
        if args.action=="validate":
            print(f"Storyboard valid. {len(plan['scenes'])} scenes.")
        elif args.action=="render":
            branding,logo = prepare_brand(plan,args.storyboard,args.brand)
            render(plan,args.out,args.resolution,args.voice,args.music,branding,logo)
            print(json.dumps(verify(args.out,plan,args.resolution)))
        elif args.action=="align":
            preflight()
            voice_info=probe(args.voice)
            require(any(s["codec_type"]=="audio" for s in voice_info["streams"]),"Supply an audio recording")
            duration=float(voice_info["format"]["duration"])
            observed=read_json(args.timestamps) if args.timestamps else recognize(args.voice,args.model)
            adjusted=reconcile(plan,observed,duration)
            args.out.parent.mkdir(parents=True,exist_ok=True)
            write_json(args.out,rebase_brand_logo(adjusted,args.storyboard,args.out))
            print(json.dumps(adjusted["alignment"]))
        else:
            print(json.dumps(verify(args.video,plan)))
    except (ValueError, KeyError, TypeError, IndexError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1,f"DOMOTION ART: {error}\n")


if __name__=="__main__":
    main()
