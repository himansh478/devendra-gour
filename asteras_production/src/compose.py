"""
Compose the Asteras cinematic explainer.
Reads a scene_plan.json and renders the final 1080x1920 MP4.
"""
import os, math, json, random, subprocess, wave
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
from render_engine import *

FFMPEG = os.environ.get("FFMPEG_BIN", "/tmp/venv/lib/python3.11/site-packages/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v9.0.2")
BASE = Path(__file__).resolve().parent.parent

def load_audio_duration(path):
    r = subprocess.run([FFMPEG, "-i", str(path), "-f","null","-"], capture_output=True, text=True)
    # parse duration
    import re
    m = re.search(r'Duration: (\d+):(\d+):(\d+\.\d+)', r.stderr)
    if m:
        h,mi,s = m.groups()
        return int(h)*3600 + int(mi)*60 + float(s)
    return None

_BG_CACHE = None
def _get_static_bg():
    global _BG_CACHE
    if _BG_CACHE is not None:
        return _BG_CACHE.copy()
    bg = make_vertical_gradient((W,H), NEAR_BLACK, DEEP_CHARCOAL)
    bg = bg.convert('RGBA')
    glow1 = make_radial_glow((W,H), (int(W*0.75), int(H*0.22)), 520, YELLOW, alpha=55)
    bg.alpha_composite(glow1)
    glow2 = make_radial_glow((W,H), (int(W*0.2), int(H*0.78)), 420, AMBER, alpha=35)
    bg.alpha_composite(glow2)
    grid = make_grid_overlay((W,H), spacing=90, color=(255,211,41,10))
    bg.alpha_composite(grid)
    _BG_CACHE = bg
    return _BG_CACHE.copy()

def draw_cinematic_bg(t, particles, seed=0):
    """Dark cinematic background with subtle grid, glow, particles."""
    bg = _get_static_bg()
    # particles
    p_layer = Image.new('RGBA', (W,H), (0,0,0,0))
    pd = ImageDraw.Draw(p_layer)
    draw_particles(pd, particles, t, color=YELLOW)
    bg.alpha_composite(p_layer)
    return bg

def draw_image_panel(img_path, box, t, label=None, zoom=1.06):
    """Draw an image in a rounded-corner panel with cinematic treatment."""
    x,y,w,h = box
    panel = Image.new('RGBA', (W,H), (0,0,0,0))
    # shadow
    shadow = Image.new('RGBA', (W,H), (0,0,0,0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle([x-6,y+10,x+w+6,y+h+10], radius=18, fill=(0,0,0,120))
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=12))
    panel.alpha_composite(shadow)

    img = load_image_safe(img_path)
    if img is None:
        # placeholder
        ph = Image.new('RGBA', (w,h), (30,32,36,255))
        phd = ImageDraw.Draw(ph)
        phd.rectangle([0,0,w-1,h-1], outline=YELLOW+(80,), width=2)
        phd.line([(0,0),(w,h)], fill=(255,211,41,40), width=1)
        phd.line([(w,0),(0,h)], fill=(255,211,41,40), width=1)
        font = get_font(28)
        center_text_local(phd, "VISUAL ASSET", font, h//2-15, (255,211,41,120), w)
        img = ph
    else:
        # ken burns
        progress = clamp(t)
        img = ken_burns(img, (w,h), progress, zoom_start=1.0, zoom_end=zoom, pan=(0.15,0.1))
        img = apply_cinematic_grade(img.convert('RGB'), contrast=1.12, brightness=0.88, saturation=0.8, warmth=0.06)
        img = img.convert('RGBA')

    # mask to rounded rect
    mask = Image.new('L', (w,h), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([0,0,w,h], radius=18, fill=255)
    img_rgba = Image.new('RGBA', (w,h), (0,0,0,0))
    img_rgba.paste(img.convert('RGBA'), (0,0))
    img_rgba.putalpha(mask)

    panel.paste(img_rgba, (x,y), img_rgba)
    # border
    d = ImageDraw.Draw(panel)
    d.rounded_rectangle([x,y,x+w,y+h], radius=18, outline=YELLOW+(90,), width=2)
    # corner accents
    for cx,cy,dx,dy in [(x,y,1,1),(x+w,y,-1,1),(x,y+h,1,-1),(x+w,y+h,-1,-1)]:
        d.line([(cx,cy),(cx+dx*28,cy)], fill=YELLOW, width=3)
        d.line([(cx,cy),(cx,cy+dy*28)], fill=YELLOW, width=3)

    if label:
        font = get_font(26, bold=True)
        bb = d.textbbox((0,0), label, font=font)
        tw,th = bb[2]-bb[0], bb[3]-bb[1]
        lx, ly = x+18, y+h-th-36
        d.rectangle([lx-10, ly-8, lx+tw+14, ly+th+10], fill=(8,10,13,200))
        d.rectangle([lx-10, ly-8, lx-6, ly+th+10], fill=YELLOW)
        d.text((lx+4, ly-2), label, font=font, fill=SOFT_WHITE)

    return panel

def center_text_local(draw, text, font, y, fill, width):
    bb = draw.textbbox((0,0), text, font=font)
    w = bb[2]-bb[0]
    draw.text(((width-w)/2, y), text, font=font, fill=fill)
    return w

def render_title_card(frame_idx, t_global, t_scene, duration, scene, particles):
    """Cinematic opening / title moment - no permanent header."""
    bg = draw_cinematic_bg(t_global, particles, seed=frame_idx)
    # big cinematic yellow glow pulse
    pulse = 0.6 + 0.4*math.sin(t_global*1.2)
    glow = make_radial_glow((W,H), (W//2, int(H*0.42)), int(420 + 30*pulse), YELLOW, alpha=int(70*pulse))
    bg.alpha_composite(glow)

    d = ImageDraw.Draw(bg)

    # small top accent line (not a header, just a cinematic mark) - fades in
    line_alpha = int(255*ease_out_cubic(t_scene/0.8))
    d.rectangle([W//2-60, 160, W//2+60, 164], fill=YELLOW+(line_alpha,))

    # main title
    title = scene.get('title', 'ASTERAS')
    subtitle = scene.get('subtitle', '')
    label = scene.get('label', '')

    # animate title in
    title_y = int(lerp(720, 660, ease_out_cubic(t_scene/1.2)))
    title_alpha = int(255*ease_out_cubic(t_scene/0.9))
    title_font = get_font(96, bold=True)

    # glow behind title
    title_layer = Image.new('RGBA', (W,H), (0,0,0,0))
    td = ImageDraw.Draw(title_layer)
    # word wrap title if needed
    words = title.split()
    lines = []
    cur = ""
    for w in words:
        test = (cur+" "+w).strip()
        bb = td.textbbox((0,0), test, font=title_font)
        if bb[2]-bb[0] < W-160:
            cur = test
        else:
            if cur: lines.append(cur)
            cur = w
    if cur: lines.append(cur)
    y = title_y
    for i,ln in enumerate(lines):
        bb = td.textbbox((0,0), ln, font=title_font)
        tw = bb[2]-bb[0]
        x = (W-tw)//2
        # shadow
        td.text((x+3, y+3), ln, font=title_font, fill=(0,0,0,title_alpha))
        # glow
        glow_layer = Image.new('RGBA', (W,H), (0,0,0,0))
        gd = ImageDraw.Draw(glow_layer)
        gd.text((x,y), ln, font=title_font, fill=YELLOW+(int(title_alpha*0.6),))
        glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(radius=14))
        bg.alpha_composite(glow_layer)
        td2 = ImageDraw.Draw(bg)
        td2.text((x,y), ln, font=title_font, fill=(255,211,41,title_alpha))
        y += 110

    # subtitle
    if subtitle and t_scene > 0.4:
        sa = int(255*ease_out_cubic((t_scene-0.4)/0.8))
        sub_font = get_font(40, bold=False)
        # wrap
        d2 = ImageDraw.Draw(bg)
        draw_text_wrapped(d2, subtitle, sub_font, W-200, W//2, y+30, fill=SOFT_WHITE+(sa,), align="center")

    # bottom label
    if label and t_scene > 0.8:
        la = int(255*ease_out_cubic((t_scene-0.8)/0.6))
        lf = get_font(28, bold=True)
        bb = ImageDraw.Draw(bg).textbbox((0,0), label, font=lf)
        tw = bb[2]-bb[0]
        lx = (W-tw)//2
        ly = H - 320
        d3 = ImageDraw.Draw(bg)
        d3.rectangle([lx-30, ly-16, lx+tw+30, ly+46], outline=YELLOW+(la,), width=2)
        d3.text((lx, ly-4), label, font=lf, fill=YELLOW+(la,))

    # cinematic letterbox hint bars (subtle)
    bar_h = 0
    d4 = ImageDraw.Draw(bg)
    # thin yellow line bottom
    d4.rectangle([120, H-220, W-120, H-218], fill=YELLOW+(40,))

    return bg

def render_statement_scene(frame_idx, t_global, t_scene, duration, scene, particles):
    """Big statement / key point scene - kinetic typography on cinematic bg."""
    bg = draw_cinematic_bg(t_global, particles, seed=frame_idx+100)
    d = ImageDraw.Draw(bg)

    # accent glow
    glow = make_radial_glow((W,H), (W//2, int(H*0.45)), 500, YELLOW, alpha=45)
    bg.alpha_composite(glow)
    d = ImageDraw.Draw(bg)

    # image if provided
    img_path = scene.get('image')
    if img_path and os.path.exists(img_path):
        # full-bleed image with darkening
        img = load_image_safe(img_path)
        if img:
            progress = clamp(t_scene / max(duration,0.1))
            frame_img = ken_burns(img, (W,H), progress, zoom_start=1.05, zoom_end=1.12, pan=(0.05,0.08))
            frame_img = apply_cinematic_grade(frame_img.convert('RGB'), contrast=1.2, brightness=0.55, saturation=0.6, warmth=0.05)
            frame_img = darken_bottom(frame_img, start=0.35, strength=0.92)
            frame_img = darken_top(frame_img, end=0.18, strength=0.5)
            bg = frame_img.convert('RGBA')
            # re-add subtle grain
            noise = make_noise_texture((W,H), seed=frame_idx, alpha=16)
            bg.alpha_composite(noise)

    d = ImageDraw.Draw(bg)

    kicker = scene.get('kicker', '')
    headline = scene.get('headline', scene.get('title',''))
    body = scene.get('body', '')

    # kicker
    y_cursor = int(H*0.52)
    if kicker:
        ka = int(255*ease_out_cubic(t_scene/0.5))
        kf = get_font(30, bold=True)
        bb = d.textbbox((0,0), kicker.upper(), font=kf)
        tw = bb[2]-bb[0]
        kx = (W-tw)//2
        d.rectangle([kx-20, y_cursor-12, kx+tw+20, y_cursor+38], fill=(255,211,41, int(30*ka/255)))
        d.rectangle([kx-20, y_cursor-12, kx-16, y_cursor+38], fill=YELLOW+(ka,))
        d.text((kx, y_cursor-4), kicker.upper(), font=kf, fill=YELLOW+(ka,))
        y_cursor += 80

    # headline
    if headline:
        ha = int(255*ease_out_cubic((t_scene-0.1)/0.7))
        hf = get_font(72, bold=True)
        # wrap
        words = headline.split()
        lines=[]; cur=""
        for w in words:
            test=(cur+" "+w).strip()
            bb=d.textbbox((0,0), test, font=hf)
            if bb[2]-bb[0] < W-160: cur=test
            else:
                if cur: lines.append(cur)
                cur=w
        if cur: lines.append(cur)
        for ln in lines[:4]:
            bb = d.textbbox((0,0), ln, font=hf)
            tw=bb[2]-bb[0]
            x=(W-tw)//2
            # text shadow
            d.text((x+2,y_cursor+2), ln, font=hf, fill=(0,0,0,ha))
            d.text((x,y_cursor), ln, font=hf, fill=SOFT_WHITE+(ha,))
            y_cursor += 88

    # yellow accent line
    if t_scene > 0.3:
        lw = int(180 * ease_out_cubic((t_scene-0.3)/0.6))
        d.rectangle([W//2 - lw//2, y_cursor+10, W//2 + lw//2, y_cursor+14], fill=YELLOW)

    # body
    if body and t_scene > 0.5:
        ba = int(255*ease_out_cubic((t_scene-0.5)/0.7))
        bf = get_font(38)
        draw_text_wrapped(d, body, bf, W-180, W//2, y_cursor+40, fill=SOFT_WHITE+(ba,), align="center", spacing=12)

    return bg

def render_image_focus_scene(frame_idx, t_global, t_scene, duration, scene, particles):
    """Real image/asset as hero with animated label."""
    bg = draw_cinematic_bg(t_global, particles, seed=frame_idx+200)
    d = ImageDraw.Draw(bg)

    headline = scene.get('headline', '')
    body = scene.get('body', '')
    label = scene.get('label', '')
    img_path = scene.get('image')

    # headline at top area
    y_top = 180
    if headline:
        hf = get_font(58, bold=True)
        ha = int(255*ease_out_cubic(t_scene/0.6))
        # small yellow kicker line
        d.rectangle([90, y_top-30, 150, y_top-26], fill=YELLOW+(ha,))
        words=headline.split(); lines=[]; cur=""
        for w in words:
            test=(cur+" "+w).strip()
            bb=d.textbbox((0,0), test, font=hf)
            if bb[2]-bb[0] < W-180: cur=test
            else:
                if cur: lines.append(cur)
                cur=w
        if cur: lines.append(cur)
        yy=y_top
        for ln in lines[:3]:
            d.text((90, yy), ln, font=hf, fill=SOFT_WHITE+(ha,))
            yy += 72
        y_top = yy + 30

    # image panel
    panel_x, panel_y = 70, y_top + 20
    panel_w, panel_h = W-140, 900
    # adjust if body exists
    if body:
        panel_h = 780
    img_layer = draw_image_panel(img_path, (panel_x, panel_y, panel_w, panel_h), t_scene/max(duration,0.1), label=label)
    bg.alpha_composite(img_layer)

    # body text below
    if body:
        ba = int(255*ease_out_cubic((t_scene-0.4)/0.7))
        bf = get_font(36)
        d = ImageDraw.Draw(bg)
        draw_text_wrapped(d, body, bf, W-160, W//2, panel_y+panel_h+40, fill=SOFT_WHITE+(ba,), align="center", spacing=10)

    return bg

def render_explainer_scene(frame_idx, t_global, t_scene, duration, scene, particles):
    """Animated explainer: diagrammatic / concept visual built in code."""
    bg = draw_cinematic_bg(t_global, particles, seed=frame_idx+300)
    d = ImageDraw.Draw(bg)

    headline = scene.get('headline', '')
    body = scene.get('body', '')
    steps = scene.get('steps', [])
    kicker = scene.get('kicker', '')

    # top section
    y = 180
    if kicker:
        kf = get_font(28, bold=True)
        ka = int(255*ease_out_cubic(t_scene/0.5))
        d.text((90, y), kicker.upper(), font=kf, fill=YELLOW+(ka,))
        y += 50
    if headline:
        hf = get_font(60, bold=True)
        ha = int(255*ease_out_cubic(t_scene/0.6))
        words=headline.split(); lines=[]; cur=""
        for w in words:
            test=(cur+" "+w).strip()
            bb=d.textbbox((0,0), test, font=hf)
            if bb[2]-bb[0] < W-180: cur=test
            else:
                if cur: lines.append(cur)
                cur=w
        if cur: lines.append(cur)
        for ln in lines[:3]:
            d.text((90, y), ln, font=hf, fill=SOFT_WHITE+(ha,))
            y += 74
        y += 10
        d.rectangle([90, y, 240, y+4], fill=YELLOW)
        y += 40

    # animated steps/cards
    if steps:
        card_h = 150
        gap = 28
        start_y = y + 20
        for i, step in enumerate(steps[:5]):
            appear = (t_scene - i*0.25) / 0.5
            if appear <= 0: continue
            a = ease_out_cubic(appear)
            alpha = int(255*a)
            x_off = int((1-a)*80)
            cy = start_y + i*(card_h+gap)
            # card bg
            card = Image.new('RGBA', (W,H), (0,0,0,0))
            cd = ImageDraw.Draw(card)
            cx0 = 90 + x_off
            cd.rounded_rectangle([cx0, cy, cx0+W-180, cy+card_h], radius=16, fill=(28,30,34,int(220*a)))
            cd.rounded_rectangle([cx0, cy, cx0+W-180, cy+card_h], radius=16, outline=YELLOW+(int(60*a),), width=1)
            # number circle
            num = str(i+1)
            cd.ellipse([cx0+20, cy+card_h//2-32, cx0+84, cy+card_h//2+32], fill=YELLOW+(int(230*a),))
            nf = get_font(36, bold=True)
            bb = cd.textbbox((0,0), num, font=nf)
            nw,nh = bb[2]-bb[0], bb[3]-bb[1]
            cd.text((cx0+52-nw//2, cy+card_h//2-nh//2-4), num, font=nf, fill=NEAR_BLACK+(alpha,))
            # step text
            sf = get_font(38, bold=False)
            st = step if isinstance(step, str) else step.get('text','')
            # wrap within card
            words=st.split(); lines=[]; cur=""
            for w in words:
                test=(cur+" "+w).strip()
                bb=cd.textbbox((0,0), test, font=sf)
                if bb[2]-bb[0] < W-320: cur=test
                else:
                    if cur: lines.append(cur)
                    cur=w
            if cur: lines.append(cur)
            ty = cy + card_h//2 - (len(lines[:2])*44)//2
            for ln in lines[:2]:
                cd.text((cx0+110, ty), ln, font=sf, fill=SOFT_WHITE+(alpha,))
                ty += 44
            bg.alpha_composite(card)

    # body at bottom
    if body:
        ba = int(255*ease_out_cubic((t_scene-0.8)/0.6))
        bf = get_font(36)
        d = ImageDraw.Draw(bg)
        draw_text_wrapped(d, body, bf, W-160, W//2, H-360, fill=MUTED_GREY+(ba,), align="center", spacing=10)

    return bg

def render_outro_scene(frame_idx, t_global, t_scene, duration, scene, particles):
    """Clean cinematic end frame."""
    bg = draw_cinematic_bg(t_global, particles, seed=frame_idx+500)
    glow = make_radial_glow((W,H), (W//2, H//2), 500, YELLOW, alpha=50)
    bg.alpha_composite(glow)
    d = ImageDraw.Draw(bg)
    headline = scene.get('headline', 'THE POINT')
    body = scene.get('body', '')
    ha = int(255*ease_out_cubic(t_scene/0.7))
    hf = get_font(72, bold=True)
    # wrap
    words=headline.split(); lines=[]; cur=""
    for w in words:
        test=(cur+" "+w).strip()
        bb=d.textbbox((0,0), test, font=hf)
        if bb[2]-bb[0] < W-180: cur=test
        else:
            if cur: lines.append(cur)
            cur=w
    if cur: lines.append(cur)
    y = int(H*0.42)
    for ln in lines:
        bb=d.textbbox((0,0), ln, font=hf)
        tw=bb[2]-bb[0]
        d.text(((W-tw)//2, y), ln, font=hf, fill=YELLOW+(ha,))
        y += 90
    if body and t_scene > 0.4:
        ba = int(255*ease_out_cubic((t_scene-0.4)/0.7))
        bf = get_font(38)
        draw_text_wrapped(d, body, bf, W-180, W//2, y+30, fill=SOFT_WHITE+(ba,), align="center", spacing=12)
    # closing line
    d.rectangle([W//2-80, H-300, W//2+80, H-296], fill=YELLOW+(int(180*ease_out_cubic(t_scene/1.0)),))
    return bg

SCENE_RENDERERS = {
    'title': render_title_card,
    'statement': render_statement_scene,
    'image_focus': render_image_focus_scene,
    'explainer': render_explainer_scene,
    'outro': render_outro_scene,
}

def render_plan(plan_path, out_path):
    plan = json.loads(Path(plan_path).read_text())
    audio = plan.get('audio')
    fps = plan.get('fps', FPS)
    scenes = plan['scenes']

    # compute total duration
    total = sum(s['duration'] for s in scenes)
    total_frames = int(math.ceil(total * fps))

    frames_dir = Path(out_path).parent / '_frames'
    frames_dir.mkdir(parents=True, exist_ok=True)
    # resume: keep existing frames

    particles = make_particle_field((W,H), n=70, seed=42, color=YELLOW)

    print(f"Rendering {total_frames} frames ({total:.2f}s) at {fps}fps...")
    frame_idx = 0
    t_global = 0.0
    for si, scene in enumerate(scenes):
        dur = scene['duration']
        n_frames = int(round(dur * fps))
        # make sure we don't drift too much
        if si == len(scenes)-1:
            n_frames = total_frames - frame_idx
        renderer = SCENE_RENDERERS.get(scene.get('type','statement'), render_statement_scene)
        for fi in range(n_frames):
            frame_path = frames_dir / f"frame_{frame_idx:06d}.jpg"
            t_scene = fi / fps
            t_global = frame_idx / fps
            if frame_path.exists():
                frame_idx += 1
                continue
            frame = renderer(frame_idx, t_global, t_scene, dur, scene, particles)
            # vignette+grain applied in ffmpeg encode step for speed
            if frame.mode != 'RGB':
                frame = frame.convert('RGB')
            frame.save(frame_path, 'JPEG', quality=95)
            frame_idx += 1
            if frame_idx % 60 == 0:
                print(f"  {frame_idx}/{total_frames} ({t_global:.1f}s)")

    print(f"Rendered {frame_idx} frames. Encoding...")

    # encode with ffmpeg
    cmd = [
        FFMPEG, '-y',
        '-framerate', str(fps),
        '-i', str(frames_dir / 'frame_%06d.jpg'),
    ]
    if audio and os.path.exists(audio):
        cmd += ['-i', audio]
    cmd += [
        '-vf', "noise=alls=3:allf=t+u,vignette=PI/4,eq=contrast=1.05:brightness=-0.01:saturation=0.95",
        '-c:v', 'libx264',
        '-preset', 'medium',
        '-crf', '22',
        '-pix_fmt', 'yuv420p',
        '-movflags', '+faststart',
    ]
    if audio and os.path.exists(audio):
        # pad audio or trim video to audio? use shortest
        cmd += ['-c:a', 'aac', '-b:a', '192k', '-shortest']
    cmd += [str(out_path)]

    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print("FFMPEG ERROR:")
        print(r.stderr[-2000:])
        raise SystemExit(1)
    print(f"Output: {out_path}")
    # cleanup frames
    import shutil
    shutil.rmtree(frames_dir)
    print("Cleaned frames.")
    return out_path

if __name__ == '__main__':
    import sys
    plan = sys.argv[1] if len(sys.argv) > 1 else str(BASE / 'src' / 'scene_plan.json')
    out = sys.argv[2] if len(sys.argv) > 2 else str(BASE / 'output' / 'asteras_cinematic_explainer_final.mp4')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    render_plan(plan, out)
