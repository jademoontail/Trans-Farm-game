"""Keep the tutorial in the Tk game root. Only the art and speech panel are visible."""
import re
import struct
import sys
import tkinter as tk
from PIL import Image, ImageTk, ImageOps

BG = '#29203e'
BORDER = '#f798d7'

def setup(tour, root):
    tour.box = tk.Frame(root, bg=BG, bd=0, highlightthickness=0)
    tour.bot = tk.Label(tour.box, bg=BG, bd=0, highlightthickness=0, padx=0, pady=0)
    tour.dialog = tk.Frame(tour.box, bg=BG, padx=16, pady=12,
                           highlightbackground=BORDER, highlightcolor=BORDER,
                           highlightthickness=3)
    tour.silhouettes = {}
    tour.shape_ok = None

def mask_data(image,xy,bubble):
    # RGNDATA uses non-overlapping rectangles ordered by scan line.
    # The panel and its outline are fully opaque. The rest follows the PNG.
    x,y=xy
    bx,by,bw,bh=bubble
    w,h=max(x+image.width,bx+bw),max(y+image.height,by+bh)
    mask=Image.new('L',(w,h))
    mask.paste(image.getchannel('A').point(lambda a:255 if a>=72 else 0),(x,y))
    mask.paste(255,(bx,by,bx+bw,by+bh))
    pixels=mask.tobytes()
    runs=bytearray()
    for row in range(h):
        line=pixels[row*w:(row+1)*w]
        for segment in re.finditer(b'\xff+',line):
            runs.extend(struct.pack('<4i',segment.start(),row,segment.end(),row+1))
    return struct.pack('<4I4i',32,1,len(runs)//16,len(runs),*mask.getbbox())+runs

def clip_child(widget,data):
    """Clip a child frame, never the game window. Windows owns a successful region."""
    if sys.platform!='win32':return False
    import ctypes as c
    from ctypes import wintypes as wt
    user=c.WinDLL('user32',use_last_error=True)
    gdi=c.WinDLL('gdi32',use_last_error=True)
    user.IsChild.argtypes=(wt.HWND,wt.HWND)
    user.IsChild.restype=wt.BOOL
    user.SetWindowRgn.argtypes=(wt.HWND,wt.HANDLE,wt.BOOL)
    user.SetWindowRgn.restype=c.c_int
    gdi.ExtCreateRegion.argtypes=(c.c_void_p,wt.DWORD,c.c_void_p)
    gdi.ExtCreateRegion.restype=wt.HANDLE
    gdi.DeleteObject.argtypes=(wt.HANDLE,)
    gdi.DeleteObject.restype=wt.BOOL
    hwnd=widget.winfo_id()
    parent=widget.master.winfo_id()
    if not user.IsChild(parent,hwnd):return False
    region=gdi.ExtCreateRegion(None,len(data),c.create_string_buffer(data))
    if not region:return False
    if not user.SetWindowRgn(hwnd,region,True):
        gdi.DeleteObject(region)
        return False
    return True

def arrange(W,H,loc,dw,dh,page,pose_for):
    intro=not loc
    sh=min(350,max(90,int(H*.42))) if intro else min(280,max(155,H//3))
    sw=min(round(sh*(.67 if intro else .56)),max(1,W-dw-26))
    gap=10
    width=sw+gap+dw
    height=max(sh,dh)
    target=None
    if intro:
        left,top,pose,side=(W-width)//2,(H-height)//2,'peace',-1
    else:
        x=max(0,min(W-4,min(t[0] for t in loc)))
        y=max(0,min(H-4,min(t[1] for t in loc)))
        right=min(W,max(x+4,max(t[0]+t[2] for t in loc)))
        bottom=min(H,max(y+4,max(t[1]+t[3] for t in loc)))
        target=(x,y,right,bottom)
        left,top,pose,side=pose_for(W,H,target,width,height,sw,sh,page)
    left=max(0,min(W-width,int(left)))
    top=max(0,min(H-height,int(top)))
    bubble=(sw+gap if side<0 else 0,(height-dh)//2,dw,dh)
    art=(0 if side<0 else dw+gap,(height-sh)//2,sw,sh)
    return (left,top,width,height),bubble,art,pose,side,target

def layout(tour,pose_for):
    r=tour.root
    W,H=r.winfo_width(),r.winfo_height()
    loc=tuple((t.winfo_rootx()-r.winfo_rootx(),t.winfo_rooty()-r.winfo_rooty(),
               t.winfo_width(),t.winfo_height()) for t in tour.targets if t.winfo_exists())
    key=W,H,tour.i,loc
    if W>1 and H>1 and key!=tour.last:
        tour.last=key
        wrap=min(430 if not loc else 330,max(160,W-245))
        for label in (tour.title,tour.counter,tour.body):
            label.config(wraplength=wrap,justify='left')
        r.update_idletasks()
        dw=min(max(1,W-105),max(wrap+44,tour.dialog.winfo_reqwidth()))
        dh=min(H,tour.dialog.winfo_reqheight())
        frame,bubble,art,pose,side,target=arrange(W,H,loc,dw,dh,tour.page,pose_for)
        if target:
            x,y,right,bottom=target
            rw,rh=right-x,bottom-y
            for edge,(u,v,c,d) in zip(tour.edges,[(x,y,rw,4),(x,bottom-4,rw,4),(x,y,4,rh),(right-4,y,4,rh)]):
                edge.place(x=u,y=v,width=c,height=d)
                edge.lift()
        else:
            for edge in tour.edges:edge.place_forget()
        ax,ay,sw,sh=art
        k=pose,side,sw,sh
        if k not in tour.photos:
            src=tour.art[pose]
            if side<0 and target:src=ImageOps.mirror(src)
            if len(tour.photos)>=24:tour.photos.clear()
            sprite=ImageOps.contain(src,(sw,sh),method=Image.Resampling.LANCZOS)
            tour.photos[k]=(sprite,ImageTk.PhotoImage(sprite,master=r))
        sprite,photo=tour.photos[k]
        px=ax+(sw-sprite.width)//2
        py=ay+(sh-sprite.height)//2
        data_key=(k,px,py,bubble)
        if data_key not in tour.silhouettes:
            if len(tour.silhouettes)>=24:tour.silhouettes.clear()
            tour.silhouettes[data_key]=mask_data(sprite,(px,py),bubble)
        left,top,width,height=frame
        bx,by,bw,bh=bubble
        tour.bot.config(image=photo)
        tour.bot.image=photo
        tour.bot.place(x=px,y=py,width=sprite.width,height=sprite.height)
        tour.dialog.place(x=bx,y=by,width=bw,height=bh)
        tour.box.place(x=left,y=top,width=width,height=height)
        tour.box.lift()
        clipped=clip_child(tour.box,tour.silhouettes[data_key])
        if not clipped and tour.shape_ok is not False:
            print('Tori: child clipping unavailable. Using the in-game dialogue background.')
        tour.shape_ok=clipped
    tour.job=r.after(180,tour.layout)
