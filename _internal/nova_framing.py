"""Nova's Studio viewport coordinates in the 1024 x 1536 artwork."""
FRAMES = (
    ('Out of This World', 17, 123, 513),
    ('Real Champions Drink Bimbosian Milk', 108, 104, 628),
    ('From Nerd to Knockout', 348, 190, 676),
    ('The Taste of Another Galaxy', 304, 155, 720),
    ('Wish Upon a Starlight', 42, 147, 532),
    ('Meet a Real Alien', 42, 263, 656),
)

def frame_for(ad):
    number = ad.get('nova_preview')
    if type(number) is int and 1 <= number <= len(FRAMES):
        return number
    key = ''.join(c for c in ad.get('title','').lower() if c.isalnum())
    for n, (name,*_) in enumerate(FRAMES,1):
        if key in {name.replace(' ','').lower(), 'novastarlight'+name.replace(' ','').lower()}:
            return n

def viewport(number, w, h):
    _, x, y, side = FRAMES[number-1]
    scale = min(w/1024,h/1536)
    a = round(x*scale)
    b = round(y*scale)
    return a,b,max(1,round(side*scale))
# Full poster viewer

def show_poster(parent, path, title):
    import tkinter as tk
    from tkinter import messagebox
    if not path.is_file():
        messagebox.showerror(title,'Missing poster. Reinstall the Nova preview pack.',parent=parent)
        return
    top=tk.Toplevel(parent)
    top.title(title+'  •  Click or press Esc to close')
    top.transient(parent.winfo_toplevel())
    top.configure(bg='#15111c')
    width,height=top.winfo_screenwidth()-48,top.winfo_screenheight()-112
    try:
        from PIL import Image,ImageTk
    except ImportError:
        from math import ceil
        original=tk.PhotoImage(master=top,file=str(path))
        photo=original.subsample(max(1,ceil(max(original.width()/width,original.height()/height))))
    else:
        with Image.open(path) as im:
            im.thumbnail((width,height),getattr(Image,'Resampling',Image).LANCZOS)
            photo=ImageTk.PhotoImage(im,master=top)
    label=tk.Label(top,image=photo,cursor='hand2',bd=0,bg='#15111c')
    label.image=photo
    label.pack()
    top.bind('<Escape>',lambda event:top.destroy())
    label.bind('<Button-1>',lambda event:top.destroy())
    top.focus_set()
