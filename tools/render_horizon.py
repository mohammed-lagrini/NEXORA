"""Original art direction from NASA/NOAA public Black Marble equirectangular input."""
import sys
import numpy as np
from PIL import Image

source, out = sys.argv[1:]
texture = np.asarray(Image.open(source).convert("RGB"),dtype="float32")/255
w,h=1180,520
cx,cy,r=722,820,624
y,x=np.mgrid[:h,:w]
nx,ny=(x-cx)/r,(cy-y)/r
rr=np.sqrt(nx*nx+ny*ny)
nz=np.sqrt(np.maximum(0,1-rr*rr))
clat,clon=np.radians([-24,9])
lat=np.arcsin(np.clip(ny*np.cos(clat)+nz*np.sin(clat),-1,1))
lon=clon+np.arctan2(nx,nz*np.cos(clat)-ny*np.sin(clat))
th,tw=texture.shape[:2]
im=texture[(((np.pi/2-lat)/np.pi)*(th-1)).astype(int),(((lon+np.pi)%(2*np.pi))/(2*np.pi)*(tw-1)).astype(int)]
lights=np.clip((im[:,:,0]-.035)*1.5,0,1)**.72
blue=im[:,:,2]
inside=rr<=1
edge=np.exp(-((rr-1)/.012)**2)
glow=np.exp(-abs(rr-1)/.042)
right=np.exp(-((x-690)/560)**2)
day=np.maximum(0,nx*.5+ny*.37+nz*.20)*.59
rays=np.exp(-((x-680)/150)**2)*right
base=np.zeros((h,w,3),dtype=np.float32)
for i,(c,b,l,d) in enumerate(zip([111,80,246],[35,30,101],[248,183,111],[23,24,54])):
    base[:,:,i] = glow * b * right + edge * c * right * (.56+.44*rays) + inside*(day*d+blue*d+lights*l)
    base[:,:,i] += inside*glow*lights*(33 if i==2 else 18)
alpha=np.clip((inside*(.91+.08*edge)+glow*.59*right),0,1)
alpha*=np.clip((x-40)/275,0,1)*np.clip((h-y)/135,0,1)
rgba=np.dstack((np.clip(base*1.34,0,255).astype('uint8'),(alpha*255).astype('uint8')))
Image.fromarray(rgba).save(out,quality=88,method=6)
