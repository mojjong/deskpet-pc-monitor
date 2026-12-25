"""Original pixel-monitor mark shared by Windows Explorer and the system tray."""
from pathlib import Path


def make_icon(size=256):
    from PIL import Image, ImageDraw
    image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(image)
    # Dark teal chassis, stepped pixel silhouette, luminous mint face.
    d.rounded_rectangle((2,2,61,61), radius=12, fill="#09282C")
    d.rounded_rectangle((8,10,55,47), radius=6, fill="#72D8BE")
    d.rounded_rectangle((11,13,52,44), radius=3, fill="#031416")
    d.rectangle((17,21,23,27), fill="#B5FF91")
    d.rectangle((40,21,46,27), fill="#B5FF91")
    d.rectangle((26,32,29,35), fill="#B5FF91")
    d.rectangle((30,35,33,38), fill="#B5FF91")
    d.rectangle((34,32,37,35), fill="#B5FF91")
    d.rectangle((16,50,47,52), fill="#306F70")
    d.rectangle((27,54,36,56), fill="#72D8BE")
    return image.resize((size,size), Image.Resampling.NEAREST)


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    make_icon().save(args.output, sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
