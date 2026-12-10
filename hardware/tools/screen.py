# 128x64 OLED page image (SYNTH page style), scaled up
from PIL import Image, ImageDraw, ImageFont
import os, matplotlib, sys
W,H=128,64
im=Image.new('L',(W,H),0); d=ImageDraw.Draw(im)
fp=os.path.join(os.path.dirname(matplotlib.__file__),'mpl-data/fonts/ttf/DejaVuSansMono.ttf')
f=ImageFont.truetype(fp,8)
d.rectangle([0,0,127,9],fill=255); d.text((2,0),'synthIO',font=f,fill=0); d.text((92,0),'SYNTH',font=f,fill=0)
d.text((0,12),'>',font=f,fill=255); d.text((7,12),'Wve',font=f,fill=255); d.text((30,12),'FM 2-op',font=f,fill=255)
rows=[('Grt',.35),('Cut',.72),('Res',.45),('Atk',.12),('Dcy',.6),('Env',.55)]
for i,(l,v) in enumerate(rows):
    x=0 if i<3 else 66; y=24+(i%3)*13
    d.text((x,y),l,font=f,fill=255); d.rectangle([x+20,y+2,x+60,y+8],outline=255); d.rectangle([x+20,y+2,x+20+int(40*v),y+8],fill=255)
im=im.resize((W*8,H*8),Image.NEAREST)
im.save(sys.argv[1])
