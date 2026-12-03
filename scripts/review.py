"""Create timed contact sheets for a rendered DOMOTION ART storyboard."""

from argparse import ArgumentParser
from pathlib import Path
from subprocess import check_output

from PIL import Image, ImageChops, ImageDraw

from domotion import probe, read_json
from timeline import FPS, require, timed_scenes, validate


def render_contacts(plan,video,out):
    info = next(s for s in probe(video)["streams"] if s["codec_type"]=="video")
    scenes = list(timed_scenes(plan))
    require(int(info["nb_frames"])==sum(count for _,_,count,_ in scenes),
            "The video and storyboard have different frame counts")
    stamps = [[offset+round((count-1)*p) for p in (0,.18,.37,.6,.82,.99)]
              for _,offset,count,_ in scenes]
    indices = sorted(set(index for row in stamps for index in row))
    selection = "+".join(f"eq(n\\,{frame})" for frame in indices)
    width,height = 160,284
    raw = check_output(["ffmpeg","-v","error","-i",str(video),"-an",
                        "-vf",f"select={selection},scale={width}:{height}:flags=area",
                        "-fps_mode","passthrough","-f","rawvideo","-pix_fmt","rgb24","pipe:1"])
    stride = width*height*3
    require(len(raw)==len(indices)*stride,"A review frame could not be decoded")
    frames = {i:Image.frombytes("RGB",(width,height),raw[j*stride:(j+1)*stride])
              for j,i in enumerate(indices)}
    out.mkdir(parents=True,exist_ok=True)
    for start in range(0,len(scenes),4):
        batch = stamps[start:start+4]
        contact = Image.new("RGB",(6*(width+7),len(batch)*(height+31)+9),"#222621")
        draw = ImageDraw.Draw(contact)
        for row,st in enumerate(batch):
            for col,index in enumerate(st):
                x,y=col*(width+7)+4,row*(height+31)+20
                contact.paste(frames[index],(x,y))
                draw.text((x,y+height+4),f"{start+row+1:02d} | {index/FPS:.2f}s",fill="white")
        contact.save(out/f"scenes-{start+1:02d}-{start+len(batch):02d}.jpg",quality=90)
    for i,st in enumerate(stamps,1):
        art = [frames[j].crop((11,67,149,196)).convert("L") for j in st]
        differences = []
        for a,b in zip(art,art[1:]):
            hist = ImageChops.difference(a,b).histogram()
            differences.append(sum(hist[15:])/(a.width*a.height))
        largest = max(differences)
        print(f"Scene {i:02d}  {st[0]/FPS:6.2f}s  visible art-pixel change {largest:5.1%}"
              +("  inspect as possible hold" if largest<.01 and i<len(stamps) else ""))


if __name__=="__main__":
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("storyboard",type=Path)
    parser.add_argument("video",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    render_contacts(validate(read_json(args.storyboard)),args.video,args.out)
