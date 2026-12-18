"""Compare four crops of the supplied design against actual browser screenshots."""
from pathlib import Path
import sys
from PIL import Image, ImageDraw, ImageFont, ImageOps

ref=Image.open(sys.argv[1]).convert("RGB")
assert ref.size==(1672,941)
root=Path(__file__).resolve().parents[1]
source=Path(sys.argv[2]) if len(sys.argv)>2 else root/"screenshots"
out=root/"visual"
out.mkdir(exist_ok=True)
panels=[
    ("landing",(0,0,834,456),"Landing"),
    ("command-center",(840,0,1672,456),"Command Center"),
    ("agent-workspace",(0,463,834,941),"AI Agent Workspace"),
    ("decision-center",(840,463,1672,941),"Decision Center")
]
try:
    font=ImageFont.truetype("DejaVuSans.ttf",15)
except OSError:
    font=ImageFont.load_default()
board=Image.new("RGB",(1672,941),(9,9,17))
for name,crop,title in panels:
    p=source/f"desktop-{name}.png"
    actual=Image.open(p).convert("RGB")
    actual=actual.crop((0,0,1672,min(941,actual.height)))
    expected=ref.crop(crop)
    h=510
    pair=Image.new("RGB",(1672,h),(11,11,20))
    draw=ImageDraw.Draw(pair)
    draw.text((14,12),f"Approved reference: {title}",font=font,fill=(248,245,255))
    draw.text((850,12),"Actual browser capture: 1,672px desktop viewport",font=font,fill=(248,245,255))
    for x,img in ((0,expected),(836,actual)):
        scaled=ImageOps.contain(img,(832,h-35),Image.Resampling.LANCZOS)
        pair.paste(scaled,(x,35))
    pair.save(out/f"compare-{name}.jpg",quality=92,subsampling=0,optimize=True)
    box_w,box_h=crop[2]-crop[0],crop[3]-crop[1]
    board.paste(ImageOps.fit(actual,(box_w,box_h),Image.Resampling.LANCZOS,centering=(.5,0)),crop[:2])
board.save(out/"actual-browser-board.jpg",quality=93,subsampling=0,optimize=True)
