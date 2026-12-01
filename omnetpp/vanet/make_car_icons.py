"""Generate the Qtenv car icons (top view, one per driving direction).

Pure visualization - these PNGs only affect how the Qtenv GUI draws the
OBUs; no simulation measurement depends on them.
"""
import os

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "images")
os.makedirs(OUT, exist_ok=True)

W, H = 28, 14


def make_car(mirror: bool) -> Image.Image:
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    # wheels (top/bottom edges, dark)
    for x0 in (4, 19):
        d.rounded_rectangle([x0, 0, x0 + 5, 2], 1, fill=(25, 25, 25, 255))
        d.rounded_rectangle([x0, 12, x0 + 5, 14], 1, fill=(25, 25, 25, 255))

    # body (red)
    d.rounded_rectangle([2, 2, 25, 12], 3, fill=(198, 40, 40, 255))

    # cabin / windows (light blue)
    d.rounded_rectangle([11, 4, 17, 10], 2, fill=(187, 222, 251, 255))
    d.line([14, 4, 14, 10], fill=(120, 160, 200, 255), width=1)

    # headlights at the front (right end), tail lights at the rear
    d.rectangle([24, 4, 25, 5], fill=(255, 244, 191, 255))
    d.rectangle([24, 9, 25, 10], fill=(255, 244, 191, 255))
    d.rectangle([2, 4, 3, 5], fill=(255, 120, 120, 255))
    d.rectangle([2, 9, 3, 10], fill=(255, 120, 120, 255))

    if mirror:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    return im


car_e = make_car(False)                            # front faces east
car_w = make_car(True)                             # front faces west
car_e.save(os.path.join(OUT, "car.png"))           # eastbound street
car_w.save(os.path.join(OUT, "carw.png"))          # westbound street
# vertical streets: rotate the east-facing car 90 degrees
car_e.rotate(90, expand=True).save(os.path.join(OUT, "carn.png"))    # north (up)
car_e.rotate(-90, expand=True).save(os.path.join(OUT, "cars.png"))   # south (down)
for name in ("car.png", "carw.png", "carn.png", "cars.png"):
    print("wrote", os.path.join(OUT, name))
