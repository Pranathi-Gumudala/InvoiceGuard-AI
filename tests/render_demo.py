"""Convert captured browser screens to a captioned presentation video (requires ffmpeg)."""
from pathlib import Path
import sys,subprocess,textwrap
from PIL import Image,ImageDraw,ImageFont
src=Path(sys.argv[1]); out=Path(sys.argv[2]); frames=src/"captioned";frames.mkdir(exist_ok=True)
font=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",24)
title=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",16)
entries=[]
for i,line in enumerate((src/"captions.tsv").read_text().splitlines()):
    name,caption=line.split("\t",1)
    image=Image.open(src/f"{name}.png").convert("RGB")
    frame=Image.new("RGB",(1440,1000),"#12352e")
    frame.paste(image,(0,0))
    draw=ImageDraw.Draw(frame)
    draw.text((30,915),f"INVOICEGUARD AI  •  {i+1:02d}/11  •  ACTUAL LOCAL UI CAPTURE",font=title,fill="#b9e9c9")
    draw.multiline_text((30,940),"\n".join(textwrap.wrap(caption,105)),font=font,fill="white",spacing=4)
    path=frames/f"{name}.png";frame.save(path);entries.append(f"file '{path.resolve()}'\nduration 17")
manifest=frames/"manifest.txt";manifest.write_text("\n".join(entries)+f"\nfile '{path.resolve()}'\n")
subprocess.run(["ffmpeg","-y","-f","concat","-safe","0","-i",str(manifest),"-vf","fps=12",
                "-c:v","libx264","-preset","fast","-crf","24","-pix_fmt","yuv420p","-movflags","+faststart",str(out)],check=True)
