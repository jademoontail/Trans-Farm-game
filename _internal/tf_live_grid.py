"""Pygame surface embedded in the original Trans-Farm residents panel."""
VERSION="1.9"
from functools import lru_cache
import tkinter as tk
from time import perf_counter
import os

def resource_snapshot(game):
    jobs = {data["product"]: name for name, data in game.job_definitions.items()}
    interval = game.get_auto_farm_interval()
    totals = {}
    for member in game.farm_members:
        manager = getattr(member, "is_manager", False)
        if not manager and interval is None:
            continue
        # Use the installed game methods, including Security and magazine effects.
        for key, amount in game.get_member_raw_rates(member).items():
            if key not in jobs:
                if not manager:
                    amount /= interval
                totals[key] = totals.get(key, 0.0) + amount
        job = member.job
        if job and job in game.researched_jobs and job in game.job_definitions:
            key = game.job_definitions[job]["product"]
            if jobs[key] == job:
                totals[key] = totals.get(key, 0.0) + game.get_member_job_output_rate(member)
    return totals

class Grid:
    def __init__(self,game,host):
        self.g=game
        self.detail=ResidentDetail(game)
        self.active=True
        self.offset=0
        self.total_rows=self.page_rows=1
        self.revision=0
        self.pending=None
        self.key=None
        self.hits=[]
        self.shakes={}
        self.shake_job=None
        os.environ['PYGAME_HIDE_SUPPORT_PROMPT']='1'
        import pygame
        pygame.font.init()
        self.pg=pygame
        self.fonts=[pygame.font.SysFont('Arial',s,bold=True) for s in (14,17)]
        self.scroll=tk.Scrollbar(host,orient='vertical',command=self.yview)
        self.scroll.pack(side='right',fill='y')
        view=tk.Frame(host,bg=game.colors['panel_dark'],height=185,width=1)
        view.pack(side='left',fill='both',expand=True)
        self.panel=tk.Label(view,bd=0,highlightthickness=0,bg=game.colors['panel_dark'],takefocus=True)
        self.panel.place(x=0,y=0,relwidth=1,relheight=1)
        self.panel.bind('<Button-1>',self.click)
        self.panel.bind('<Configure>',lambda e:self.refresh())
        self.panel.bind('<Map>',lambda e:self.invalidate())
        for key,step in [('Prior',-1),('Next',1)]:
            self.panel.bind('<'+key+'>',lambda e,d=step:self.move(d*self.page_rows))
        self.timer=self.panel.after(200,self.poll)

    def invalidate(self):
        self.revision+=1
        if self.pending is None:
            self.pending=self.panel.after_idle(self.repaint)

    def repaint(self):
        self.pending=None
        self.detail.sync()
        self.refresh()

    def yview(self,command,*args):
        if command=='moveto':
            self.offset=max(0,round(float(args[0])*self.total_rows))
            self.refresh()
        elif command=='scroll':
            self.move(int(args[0])*(self.page_rows if args[1]=='pages' else 1))

    def stop_shakes(self):
        if self.shake_job is not None:
            self.panel.after_cancel(self.shake_job)
            self.shake_job=None
        self.shakes.clear()

    def shake(self,rect,member,image):
        if not self.active or not self.panel.winfo_ismapped():return
        self.shakes[id(member)]=(rect,image,perf_counter())
        if self.shake_job is not None:self.panel.after_cancel(self.shake_job)
        self.shake_frame()

    def shake_frame(self):
        # Replace only the portrait pixels, leaving cards and text untouched.
        from PIL import Image,ImageTk
        self.shake_job=None
        now=perf_counter()
        offsets=(-7,7,-6,5,-4,3,-2,1,0)
        for ident,(rect,image,began) in list(self.shakes.items()):
            frame=min(len(offsets)-1,int((now-began)/.028))
            if frame==len(offsets)-1:del self.shakes[ident]
            tile=self.pg.Surface((88,88))
            tile.fill(self.g.colors['panel'])
            self.pg.draw.rect(tile,self.g.colors['cream'],(0,0,88,88),border_radius=5)
            portrait=self.portrait(image)
            tile.blit(portrait,portrait.get_rect(center=(44+offsets[frame],44)))
            pixels=Image.frombytes('RGB',(88,88),self.pg.image.tobytes(tile,'RGB'))
            fragment=ImageTk.PhotoImage(pixels,master=self.panel)
            x,y=rect.x+5,rect.y+5
            width=min(88,self.panel.winfo_width()-x)
            height=min(88,self.panel.winfo_height()-y)
            if min(width,height)>0:
                self.panel.tk.call(str(self.photo),'copy',str(fragment),'-from',0,0,width,height,'-to',x,y)
        if self.shakes:self.shake_job=self.panel.after(16,self.shake_frame)

    def poll(self):
        self.timer=None
        if not self.active:return
        self.detail.sync()
        self.refresh()
        self.timer=self.panel.after(200,self.poll)

    def move(self,step):
        self.offset=max(0,self.offset+step)
        self.refresh()

    def compare(self):
        g=self.g
        if not g.farm_members:
            self.detail.report("Load a save or recruit a resident first." )
            return
        keys=list(g.resources)
        start=perf_counter()
        old={k:g.get_resource_rate(k) for k in keys}
        mid=perf_counter()
        new=resource_snapshot(g)
        end=perf_counter()
        errors=[k for k in keys if old[k]!=new.get(k,0.)]
        summary=("Different rates for "+", ".join(errors[:8])) if errors else "All checked rates match."
        self.detail.report(f"{len(keys)} resources, {len(g.farm_members)} residents\n\nOriginal calculation   {(mid-start)*1000:.2f} ms\nSingle pass   {(end-mid)*1000:.2f} ms\n\n{summary}\nOne calculation sample. Excludes drawing and other game logic." )

    def click(self,event):
        if hasattr(self,'compare_rect') and self.compare_rect.collidepoint(event.x,event.y):
            self.compare()
            return
        for rect,index,member,image in self.hits:
            if not rect.collidepoint(event.x,event.y):continue
            if index>=len(self.g.farm_members) or self.g.farm_members[index] is not member:
                self.refresh()
                return
            if event.x<rect.left+100:
                self.shake(rect,member,image)
                self.g.harvest_member(index,None)
            else:
                self.detail.show(member)
            break

    @lru_cache(96)
    def portrait(self,photo):
        from PIL import ImageTk,Image
        try:
            im=ImageTk.getimage(photo).convert('RGBA')
        except Exception:
            im=Image.open(__import__('io').BytesIO(photo.data(format='png'))).convert('RGBA')
        im.thumbnail((88,88),Image.Resampling.LANCZOS)
        return self.pg.image.frombytes(im.tobytes(),im.size,'RGBA')

    def refresh(self):
        if not self.active or not self.panel.winfo_ismapped():return
        from PIL import Image,ImageTk
        w,h=self.panel.winfo_width(),self.panel.winfo_height()
        if w<80 or h<40:return
        cols=max(1,w//240)
        rows=max(1,(h-50)//104)
        members=self.g.farm_members
        self.page_rows=rows
        self.total_rows=max(1,(len(members)+cols-1)//cols)
        self.offset=min(self.offset,max(0,self.total_rows-rows))
        self.scroll.set(self.offset/self.total_rows,min(1,(self.offset+rows)/self.total_rows))
        start=self.offset*cols
        visible=members[start:start+cols*rows]
        key=(w,h,start,len(members),tuple((id(m),m.current_name,m.form_name,m.job,m.portrait) for m in visible))
        if self.key==key:return
        self.stop_shakes()
        self.hits=[]
        pg=self.pg
        surface=pg.Surface((w,h))
        colors=self.g.colors
        surface.fill(colors['panel_dark'])
        def write(s,x,y,color,large=False):
            surface.blit(self.fonts[int(large)].render(str(s),True,colors[color]),(x,y))
        pg.draw.rect(surface,colors['panel'],(0,0,w,43),border_radius=8)
        pg.draw.rect(surface,colors['accent_light'],(0,0,5,43),border_radius=2)
        self.compare_rect=pg.Rect(w-130,6,123,31)
        surface.set_clip((0,0,max(1,w-136),43))
        write('Live roster',14,11,'text',True)
        if w>=340:write(f'{start+1 if visible else 0}-{start+len(visible)} of {len(members)}',122,13,'gold')
        surface.set_clip(None)
        pg.draw.rect(surface,colors['accent'],self.compare_rect,border_radius=6)
        write('Compare rates',w-118,13,'text')
        if not visible:
            write('Your roster is empty',14,61,'gold',True)
            write('Transform a volunteer in the barn above.',14,91,'text')
            write('Select a portrait to harvest or a name for details.',14,116,'accent_light')
        for i,m in enumerate(visible):
            rect=pg.Rect((i%cols)*w//cols+2,i//cols*104+49,w//cols-5,99)
            image=self.g.load_photo(m.portrait,target_size=131)
            pg.draw.rect(surface,colors['panel'],rect,border_radius=8)
            surface.set_clip(rect)
            x,y=rect.topleft
            pg.draw.rect(surface,colors['cream'],(x+5,y+5,88,88),border_radius=5)
            photo=self.portrait(image)
            surface.blit(photo,photo.get_rect(center=(x+49,y+49)))
            write(m.current_name,x+100,y+8,'text',True)
            write(m.form_name,x+100,y+34,'accent_light')
            write(m.job or ('Manager' if m.is_manager else 'Farmhand'),x+100,y+54,'text')
            write('Open card >',x+100,y+76,'gold')
            surface.set_clip(None)
            self.hits.append((rect,start+i,m,image))
        img=Image.frombytes('RGB',(w,h),pg.image.tobytes(surface,'RGB'))
        # Allow the last partially visible row to animate without expanding Tk's image.
        self.photo=ImageTk.PhotoImage(img,master=self.panel)
        self.panel.config(image=self.photo)
        self.key=key

# Pillow decoding happens off-thread. Only the game thread creates Tk images.
from concurrent.futures import ThreadPoolExecutor
from collections import OrderedDict
from PIL import Image,ImageTk
from pathlib import Path
import inspect,textwrap

_decoder=ThreadPoolExecutor(max_workers=1,thread_name_prefix='Magazine')
@lru_cache(maxsize=80)
def _decode(path,w,h,stamp):
    with Image.open(path) as im:
        im.thumbnail((w,h),Image.Resampling.LANCZOS)
        result=Image.new('RGBA',(w,h))
        result.paste(im.convert('RGBA'),((w-im.width)//2,0))
        return result

def _preview(self,path,w,h):
    w,h=max(1,int(w)),max(1,int(h))
    key=path,w,h
    if not hasattr(self,'_tiles'):
        self._tiles=OrderedDict()
        self._tasks={}
        self._check=None
    if key not in self._tiles:
        placeholder=Image.new('RGBA',(w,h),(0,0,0,0))
        self._tiles[key]=ImageTk.PhotoImage(placeholder,master=self.cv)
        try:stamp=Path(path).stat().st_mtime_ns
        except OSError:stamp=0
        self._tasks[key]=_decoder.submit(_decode,path,w,h,stamp)
        if self._check is None:self._check=self.after(20,self._finish_tiles)
        while len(self._tiles)>64:
            old,_=self._tiles.popitem(last=False)
            task=self._tasks.pop(old,None)
            if task:task.cancel()
    self._tiles.move_to_end(key)
    photo=self._tiles[key]
    self.visible_images.append(photo)
    return photo

def _finish_tiles(self):
    self._check=None
    for key,task in list(self._tasks.items()):
        if not task.done():continue
        del self._tasks[key]
        if task.cancelled() or key not in self._tiles:continue
        try:self._tiles[key].paste(task.result())
        except (OSError,ValueError,Image.DecompressionBombError) as err:
            print('Cannot load magazine cover',key[0],err)
    if self._tasks:self._check=self.after(20,self._finish_tiles)

def install_rack(module):
    cls=module.Rack
    cls._tf_magazine_rack=True
    if getattr(cls,'_live04',False):return
    # Keep the game's own layout, drag/drop regions and article handlers.
    draw=textwrap.dedent(inspect.getsource(cls.draw))
    old="scene = self.picture(self.art / 'rack-empty.png', w, shelf_h)"
    origin="cx, cy = (w-scene.width())/2, (shelf_h-scene.height())/2"
    if draw.count(old)!=1 or draw.count(origin)!=1:
        print('Different magazine layout detected. Using the original rack.')
        return
    draw=draw.replace(old,old.replace('w, shelf_h','w, h'))
    draw=draw.replace(origin,'cx, cy = (w-scene.width())/2, min((h-scene.height())/2, shelf_h-scene.height())')
    for path in ("self.art/'Covers'/(key+'.png')","self.books[book]"):
        target='self.picture('+path+', cell-4,'
        draw=draw.replace(target,target.replace('self.picture','self._preview'))
    namespace={}
    exec(compile(draw,'<Live magazine rack>','exec'),vars(module),namespace)
    original_cleanup=cls.cleanup
    def cleanup(self,event):
        if event.widget==self and hasattr(self,'_tasks'):
            if self._check is not None:self.after_cancel(self._check)
            for task in self._tasks.values():task.cancel()
            self._tasks.clear()
            self._tiles.clear()
        original_cleanup(self,event)
    cls.cleanup=cleanup
    cls._preview=_preview
    cls._finish_tiles=_finish_tiles
    cls.draw=namespace['draw']
    cls._live04=True

class ApartmentMeter:
    """The requested width stays at one pixel. Only allocated space is used."""
    def __init__(self,game):
        from tkinter.font import Font
        self.colors=game.colors
        self.font=Font(root=game.root,family='Arial',size=8,weight='bold')
        self.height=max(22,self.font.metrics('linespace')+6)
        self.cv=tk.Canvas(game.apartment_summary_slots,width=1,height=self.height,
                          bg=self.colors['panel_dark'],highlightthickness=0,bd=0)
        self.cv.pack(fill='x',expand=True)
        self.values=None
        self.last=None
        self.cv.bind('<Configure>',self.draw)

    def update(self,used,capacity):
        if self.values!=(used,capacity):
            self.values=(used,capacity)
            self.draw()

    def draw(self,event=None):
        if self.values is None:return
        w=event.width if event else self.cv.winfo_width()
        if w<3 or self.last==(w,self.values):return
        used,capacity=self.values
        free=max(0,capacity-used)
        fill=min(1,max(0,used/capacity)) if capacity else 0
        pct=int(100*fill)
        summary=f'{used}/{capacity}   •   {free} free'
        compact=f'{used}/{capacity}'
        overflow=self.font.measure(summary)+12+capacity*14>w
        if overflow:summary=f'{pct}%   •   '+summary
        for text in (summary,compact,f'{pct}%'):
            if self.font.measure(text)+34<=w:break
        width=w-self.font.measure(text)-10
        cv,c=self.cv,self.colors
        cv.delete('all')
        y=self.height//2
        if width>=10:
            if not overflow:
                for i in range(capacity):
                    x=i*14+6
                    color=c['accent_light'] if i<used else c['green']
                    cv.create_oval(x-4,y-4,x+4,y+4,outline=color,width=2,
                                   fill=color if i<used else '')
            else:
                cv.create_rectangle(1,y-5,width,y+5,fill=c['panel'],outline=c['green'])
                pixels=round((width-2)*fill)
                if pixels:
                    cv.create_rectangle(2,y-4,2+pixels,y+4,outline='',
                                        fill=c['gold'] if fill==1 else c['accent_light'])
        cv.create_text(w-2,y,text=text,font=self.font,anchor='e',fill=c['text'])
        self.last=w,self.values

def apartment_summary(game):
    if not hasattr(game,'apartment_summary_slots'):return
    meter=getattr(game,'_tf_meter',None)
    if meter is None or meter.cv.master is not game.apartment_summary_slots:
        meter=game._tf_meter=ApartmentMeter(game)
    meter.update(game.get_apartment_occupancy(),game.get_farmhand_capacity())

def live_index(game,member):
    # The game's handlers already ignore indices beyond the current roster.
    return next((i for i,m in enumerate(game.farm_members) if m is member),len(game.farm_members))

class ResidentDetail:
    """An in-place alternate view of the barn. It never requests more space."""
    def __init__(self,game):
        self.g=game
        self.win=self.member=self.signature=None
        self.mode=None
        game.root.bind('<Escape>',self.escape,add='+')

    def escape(self,event=None):
        if getattr(self.g,"_live_pages",None):
            import tf_panels
            return tf_panels.escape(self.g)
        if self.win is None or not self.win.winfo_ismapped():return
        if self.mode=='card':self.close()
        else:self.back()
        return 'break'

    def close(self,event=None):
        frame=self.win
        self.win=self.member=self.signature=self.mode=None
        if frame is not None and frame.winfo_exists():frame.destroy()

    def back(self):
        if self.member is None:self.close()
        else:self.show(self.member)

    def _wheel(self,event):
        if self.win is None:return
        step=-1 if getattr(event,'num',0)==4 or getattr(event,'delta',0)>0 else 1
        self.canvas.yview_scroll(step*3,'units')
        return 'break'

    def bind_wheel(self,widget):
        if isinstance(widget,tk.Menu):return
        for seq in ('<MouseWheel>','<Button-4>','<Button-5>'):
            widget.bind(seq,self._wheel)
        for child in widget.winfo_children():self.bind_wheel(child)

    def page(self,mode,title):
        g=self.g
        c=g.colors
        self.mode=mode
        self.signature=None
        if self.win is None:
            self.win=tk.Frame(g._tf_barn,bg=c['panel_dark'])
            self.win.place(x=0,y=0,relwidth=1,relheight=1)
        for child in self.win.winfo_children():child.destroy()
        self.win.lift()
        bar=tk.Frame(self.win,bg=c['panel_dark'])
        bar.pack(fill='x')
        tk.Button(bar,text='Back to barn',command=self.close,bg=c['panel'],fg='white',
                  font=('Arial',9,'bold'),relief='flat',padx=8).pack(side='right',padx=3,pady=2)
        if mode!='card' and self.member is not None:
            tk.Button(bar,text='Back to card',command=self.back,bg=c['accent'],fg='white',
                      relief='flat',padx=8).pack(side='right',padx=3)
        self.heading=tk.Label(bar,text=title,bg=c['panel_dark'],fg=c['gold'],
                              font=('Arial',10,'bold'),anchor='w')
        self.heading.pack(side='left',padx=6,fill='x',expand=True)
        canvas=self.canvas=tk.Canvas(self.win,width=1,height=1,bg=c['panel_dark'],
                                     bd=0,highlightthickness=0,yscrollincrement=16)
        scroll=tk.Scrollbar(self.win,orient='vertical',command=canvas.yview)
        scroll.pack(side='right',fill='y')
        canvas.pack(side='left',fill='both',expand=True)
        canvas.configure(yscrollcommand=scroll.set)
        body=self.body=tk.Frame(canvas,bg=c['panel_dark'])
        item=canvas.create_window(0,0,anchor='nw',window=body)
        def resize(event):
            canvas.itemconfigure(item,width=event.width,
                                 height=max(258,event.height) if mode=='card' else 0)
        canvas.bind('<Configure>',resize)
        body.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
        self.win.focus_set()
        return body

    def show(self,member):
        self.member=member
        self.page('card','Farmhand details')
        self.sync()

    def gifts(self,member):
        if self.member is not member or live_index(self.g,member)>=len(self.g.farm_members):return
        content=self.page('gifts','Give items')
        self.g._tf_inline_gifts(member,content,self.heading)
        self.bind_wheel(self.canvas)

    def cheeses(self,member,recipes):
        g=self.g
        content=self.page('cheese','Cheesemaking')
        c=g.colors
        current=set(getattr(member,'cheese_types',['Cow Cheese']))
        choices={}
        def apply():
            if member is not self.member or live_index(g,member)>=len(g.farm_members):return
            chosen=[k for k,v in choices.items() if v.get()]
            if not chosen:
                self.heading.config(text='Select at least one cheese.')
                return
            member.cheese_types=chosen
            member.cheese_recipe_index=0
            g.refresh_farm_members()
            g.update_ui()
            self.back()
        tk.Button(content,text='Use selected cheeses',command=apply,bg=c['green'],fg='white',
                  relief='flat',pady=4).pack(fill='x',padx=6,pady=3)
        tk.Label(content,text='Each additional cheese slows production by 10%.',
                 bg=c['panel_dark'],fg=c['text']).pack(pady=3)
        for name,(milk,output) in recipes.items():
            if not g.is_cheese_unlocked(name):continue
            var=tk.BooleanVar(master=content,value=name in current)
            choices[name]=var
            tk.Checkbutton(content,text=f'{name}: 10 {milk} → 1 {output}',variable=var,
                           anchor='w',bg=c['cream'],fg=c['dark_text']).pack(fill='x',padx=6,pady=1)
        self.bind_wheel(self.canvas)

    def report(self,text):
        body=self.page('rates','Resource rate comparison')
        tk.Label(body,text=text,justify='left',bg=self.g.colors['panel_dark'],
                 fg=self.g.colors['text'],font=('Arial',10),wraplength=380).pack(anchor='w',padx=14,pady=10)
        self.bind_wheel(self.canvas)

    def sync(self):
        if self.win is None:return
        if not self.win.winfo_exists():
            self.close()
            return
        g,m=self.g,self.member
        if m is None:return
        index=live_index(g,m)
        if index==len(g.farm_members):
            self.close()
            return
        if self.mode!='card':return
        key=(index,g._tf_grid.revision,m.job,m.current_name,m.form_name,
             frozenset(g.researched_jobs),getattr(m,'equipped_collar',None))
        if self.signature==key:return
        for widget in self.body.winfo_children():widget.destroy()
        g._tf_build_one(self.body,index,m)
        # Apply the Security integration to just the selected resident.
        import sys
        security=sys.modules.get('security_integration')
        if security and hasattr(security,'decorate_cards'):
            class OneResident:
                farm_members=[m]
                def __getattr__(self,name):return getattr(g,name)
            security.decorate_cards(OneResident(),self.body)
        self.bind_wheel(self.canvas)
        self.signature=key
