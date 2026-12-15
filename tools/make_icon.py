"""Generates assets/icon.ico and assets/icon.png (needs Pillow)."""
import colorsys
import os
from PIL import Image, ImageDraw

S = 1024  # draw large, downscale for smooth edges
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle((40, 40, S - 40, S - 40), radius=210, fill=(20, 22, 30, 255))

# keyboard keys
for row in range(3):
    for col in range(5):
        x0 = 150 + col * 150
        y0 = 250 + row * 135
        d.rounded_rectangle((x0, y0, x0 + 120, y0 + 105), radius=26, fill=(52, 58, 78, 255))
for col, hue in ((1, 0.55), (2, 0.55), (3, 0.55)):
    r, g, b = colorsys.hsv_to_rgb(hue, 0.7, 1.0)
    x0 = 150 + col * 150
    d.rounded_rectangle((x0, 385, x0 + 120, 490), radius=26,
                        fill=(int(r * 255), int(g * 255), int(b * 255), 255))

# rainbow edge strip
x0, x1, y0, y1 = 150, 874, 720, 800
strip = Image.new("RGBA", (x1 - x0, y1 - y0))
sp = strip.load()
for x in range(strip.width):
    r, g, b = colorsys.hsv_to_rgb(x / strip.width * 0.85, 0.9, 1.0)
    for y in range(strip.height):
        sp[x, y] = (int(r * 255), int(g * 255), int(b * 255), 255)
mask = Image.new("L", strip.size, 0)
ImageDraw.Draw(mask).rounded_rectangle((0, 0, strip.width, strip.height), radius=40, fill=255)
img.paste(strip, (x0, y0), mask)

out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")
os.makedirs(out, exist_ok=True)
img.resize((256, 256), Image.LANCZOS).save(os.path.join(out, "icon.png"))
img.save(os.path.join(out, "icon.ico"),
         sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("icon written")
