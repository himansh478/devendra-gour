"""
Asteras Cinematic Explainer - Render Engine
Dark cinematic yellow-accented 9:16 vertical video renderer.
Uses PIL + numpy + ffmpeg (imageio-ffmpeg binary).
"""
import os, math, json, random, subprocess, struct, wave
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance, ImageChops

# --- Brand palette ---
DEEP_CHARCOAL = (16, 17, 19)
NEAR_BLACK = (8, 10, 13)
YELLOW = (255, 211, 41)
AMBER = (217, 154, 22)
SOFT_WHITE = (243, 241, 232)
MUTED_GREY = (133, 135, 139)
CYAN = (85, 200, 213)

W, H = 1080, 1920
FPS = 30

def hex_rgb(h):
    h=h.lstrip('#')
    return tuple(int(h[i:i+2],16) for i in (0,2,4))

def lerp(a,b,t): return a + (b-a)*t
def clamp(x, lo=0, hi=1): return max(lo, min(hi, x))
def ease_out_cubic(t): t=clamp(t); return 1 - (1-t)**3
def ease_in_out(t): t=clamp(t); return t*t*(3-2*t)
def ease_out_back(t):
    t=clamp(t); c1=1.70158; c3=c1+1; return 1 + c3*((t-1)**3) + c1*((t-1)**2)

def get_font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
        "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def make_vertical_gradient(size, top_color, bottom_color):
    w,h = size
    base = np.zeros((h,w,3), dtype=np.uint8)
    for i,(c1,c2) in enumerate(zip(top_color, bottom_color)):
        base[:,:,i] = np.linspace(c1,c2,h, dtype=np.uint8)[:,None]
    return Image.fromarray(base, 'RGB')

def make_radial_glow(size, center, radius, color, alpha=255):
    w,h = size
    Y,X = np.ogrid[:h,:w]
    cx,cy = center
    dist = np.sqrt((X-cx)**2 + (Y-cy)**2)
    a = np.clip(1 - dist/max(radius,1), 0, 1)
    a = (a**2 * alpha).astype(np.uint8)
    img = np.zeros((h,w,4), dtype=np.uint8)
    img[:,:,0]=color[0]; img[:,:,1]=color[1]; img[:,:,2]=color[2]; img[:,:,3]=a
    return Image.fromarray(img, 'RGBA')

def add_film_grain(img, intensity=0.04, seed=None):
    if seed is not None:
        rng = np.random.default_rng(seed)
        noise = rng.normal(0, intensity*255, (img.size[1], img.size[0], 3))
    else:
        noise = np.random.normal(0, intensity*255, (img.size[1], img.size[0], 3))
    arr = np.array(img).astype(np.float32) + noise
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, img.mode)

def add_vignette(img, strength=0.6):
    w,h = img.size
    Y,X = np.ogrid[:h,:w]
    cx,cy = w/2, h/2
    r = np.sqrt(((X-cx)/(w*0.75))**2 + ((Y-cy)/(h*0.75))**2)
    mask = np.clip(1 - r*strength, 0, 1)
    arr = np.array(img).astype(np.float32)
    arr *= mask[:,:,None]
    return Image.fromarray(np.clip(arr,0,255).astype(np.uint8), img.mode)

def draw_text_wrapped(draw, text, font, max_width, x, y, fill, anchor="la", spacing=10, align="left"):
    words = text.split()
    lines = []
    line = ""
    for word in words:
        test = (line + " " + word).strip()
        bbox = draw.textbbox((0,0), test, font=font)
        if bbox[2]-bbox[0] <= max_width:
            line = test
        else:
            if line: lines.append(line)
            line = word
    if line: lines.append(line)
    # compute total height
    heights = []
    for ln in lines:
        bb = draw.textbbox((0,0), ln, font=font)
        heights.append(bb[3]-bb[1])
    total_h = sum(heights) + spacing*(len(lines)-1)
    cy = y
    for i, ln in enumerate(lines):
        bb = draw.textbbox((0,0), ln, font=font)
        lw = bb[2]-bb[0]
        if align == "center":
            dx = x - lw/2
        elif align == "right":
            dx = x - lw
        else:
            dx = x
        draw.text((dx, cy), ln, font=font, fill=fill)
        cy += heights[i] + spacing
    return cy  # bottom y

def fit_cover(img, size):
    tw,th = size
    sw,sh = img.size
    scale = max(tw/sw, th/sh)
    nw,nh = int(sw*scale), int(sh*scale)
    img = img.resize((nw,nh), Image.LANCZOS)
    left = (nw-tw)//2
    top = (nh-th)//2
    return img.crop((left, top, left+tw, top+th))

def fit_contain(img, size, bg=(0,0,0,0)):
    tw,th = size
    sw,sh = img.size
    scale = min(tw/sw, th/sh)
    nw,nh = int(sw*scale), int(sh*scale)
    img = img.resize((nw,nh), Image.LANCZOS)
    canvas = Image.new('RGBA', size, bg)
    canvas.paste(img, ((tw-nw)//2, (th-nh)//2), img if img.mode=='RGBA' else None)
    return canvas

def rounded_rect(draw, xy, radius, fill):
    draw.rounded_rectangle(xy, radius=radius, fill=fill)

def draw_label(draw, text, x, y, font, fg=SOFT_WHITE, bg=(255,211,41,30), accent=YELLOW, pad_x=18, pad_y=10):
    bb = draw.textbbox((0,0), text, font=font)
    tw,th = bb[2]-bb[0], bb[3]-bb[1]
    # accent bar
    draw.rectangle([x, y, x+4, y+th+pad_y*2], fill=accent)
    draw.rectangle([x+4, y, x+tw+pad_x*2+4, y+th+pad_y*2], fill=bg)
    draw.text((x+pad_x+4, y+pad_y-2), text, font=font, fill=fg)
    return tw+pad_x*2+8, th+pad_y*2

def draw_accent_line(draw, x, y, w, color=YELLOW, thickness=3):
    draw.rectangle([x, y, x+w, y+thickness], fill=color)

def make_noise_texture(size, seed=0, alpha=18):
    rng = np.random.default_rng(seed)
    n = rng.integers(0, 255, (size[1], size[0]), dtype=np.uint8)
    img = np.zeros((size[1], size[0], 4), dtype=np.uint8)
    img[:,:,0]=n; img[:,:,1]=n; img[:,:,2]=n; img[:,:,3]=alpha
    return Image.fromarray(img, 'RGBA')

def make_grid_overlay(size, spacing=80, color=(255,211,41,18)):
    img = Image.new('RGBA', size, (0,0,0,0))
    draw = ImageDraw.Draw(img)
    w,h = size
    for x in range(0,w,spacing):
        draw.line([(x,0),(x,h)], fill=color, width=1)
    for y in range(0,h,spacing):
        draw.line([(0,y),(w,y)], fill=color, width=1)
    return img

def draw_glow_text(base_img, pos, text, font, fill=YELLOW, glow_color=(255,211,41), glow_radius=12, glow_strength=180):
    # render text on separate layer
    layer = Image.new('RGBA', base_img.size, (0,0,0,0))
    d = ImageDraw.Draw(layer)
    d.text(pos, text, font=font, fill=fill)
    # glow
    glow = Image.new('RGBA', base_img.size, (0,0,0,0))
    gd = ImageDraw.Draw(glow)
    gd.text(pos, text, font=font, fill=glow_color+(glow_strength,))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=glow_radius))
    base_img.alpha_composite(glow)
    base_img.alpha_composite(layer)
    return base_img

def center_text(draw, text, font, y, fill, W=W):
    bb = draw.textbbox((0,0), text, font=font)
    w = bb[2]-bb[0]
    draw.text(((W-w)/2, y), text, font=font, fill=fill)
    return w

def draw_progress_bar(draw, x,y,w,h, progress, bg=(255,255,255,30), fg=YELLOW):
    draw.rounded_rectangle([x,y,x+w,y+h], radius=h//2, fill=bg)
    pw = int(w*clamp(progress))
    if pw>0:
        draw.rounded_rectangle([x,y,x+pw,y+h], radius=h//2, fill=fg)

def make_particle_field(size, n=60, seed=0, color=YELLOW):
    rng = np.random.default_rng(seed)
    pts = []
    for _ in range(n):
        pts.append({
            'x': rng.uniform(0, size[0]),
            'y': rng.uniform(0, size[1]),
            'r': rng.uniform(1.5, 4.5),
            'a': rng.uniform(30, 120),
            'speed': rng.uniform(0.2, 0.8),
            'phase': rng.uniform(0, math.pi*2),
        })
    return pts

def draw_particles(draw, particles, t, color=YELLOW, drift=(0,-15)):
    for p in particles:
        x = p['x'] + math.sin(t*p['speed'] + p['phase'])*18 + drift[0]*t*0.02
        y = p['y'] + drift[1]*t*p['speed']*0.3
        # wrap
        y = y % H
        x = x % W
        r = p['r']
        a = int(p['a'] * (0.6 + 0.4*math.sin(t*1.5 + p['phase'])))
        draw.ellipse([x-r, y-r, x+r, y+r], fill=color+(a,))

def hex_to_rgba(color, a=255):
    if len(color)==3: return color+(a,)
    return color

def compose_frame(layers):
    """layers: list of RGBA Images same size, bottom to top"""
    base = Image.new('RGBA', (W,H), NEAR_BLACK+(255,))
    for layer in layers:
        if layer is None: continue
        if layer.mode != 'RGBA':
            layer = layer.convert('RGBA')
        base.alpha_composite(layer)
    return base.convert('RGB')

def load_image_safe(path):
    try:
        img = Image.open(path).convert('RGBA')
        return img
    except Exception:
        return None

def ken_burns(img, frame_size, t, zoom_start=1.0, zoom_end=1.08, pan=(0,0)):
    """t in 0..1. Returns RGBA frame."""
    tw,th = frame_size
    sw,sh = img.size
    zoom = lerp(zoom_start, zoom_end, ease_in_out(t))
    # cover size
    scale = max(tw/sw, th/sh) * zoom
    nw,nh = int(sw*scale), int(sh*scale)
    resized = img.resize((nw,nh), Image.LANCZOS)
    # pan offset
    max_x = max(0, (nw-tw)//2)
    max_y = max(0, (nh-th)//2)
    ox = int(max_x * pan[0] * (t-0.5)*2)
    oy = int(max_y * pan[1] * (t-0.5)*2)
    cx = (nw-tw)//2 + ox
    cy = (nh-th)//2 + oy
    cx = max(0, min(nw-tw, cx))
    cy = max(0, min(nh-th, cy))
    cropped = resized.crop((cx, cy, cx+tw, cy+th))
    return cropped

def apply_cinematic_grade(img, contrast=1.15, brightness=0.92, saturation=0.75, warmth=0.08):
    img = ImageEnhance.Contrast(img).enhance(contrast)
    img = ImageEnhance.Brightness(img).enhance(brightness)
    img = ImageEnhance.Color(img).enhance(saturation)
    # warmth
    arr = np.array(img).astype(np.float32)
    arr[:,:,0] = np.clip(arr[:,:,0] * (1+warmth), 0, 255)
    arr[:,:,2] = np.clip(arr[:,:,2] * (1-warmth*0.5), 0, 255)
    return Image.fromarray(arr.astype(np.uint8), 'RGB')

def darken_bottom(img, start=0.45, strength=0.85):
    """Darken bottom portion for text legibility."""
    w,h = img.size
    arr = np.array(img).astype(np.float32)
    y = np.linspace(0,1,h)[:,None]
    mask = np.where(y > start, 1 - ((y-start)/(1-start))*strength, 1.0)
    arr *= mask[:,:,None]
    return Image.fromarray(np.clip(arr,0,255).astype(np.uint8))

def darken_top(img, end=0.25, strength=0.6):
    w,h = img.size
    arr = np.array(img).astype(np.float32)
    y = np.linspace(0,1,h)[:,None]
    mask = np.where(y < end, 1 - ((end-y)/end)*strength, 1.0)
    arr *= mask[:,:,None]
    return Image.fromarray(np.clip(arr,0,255).astype(np.uint8))

def make_scene_base():
    return make_vertical_gradient((W,H), NEAR_BLACK, DEEP_CHARCOAL)
