"""Typeset a news headline without implying a photograph depicts the named team."""

from hashlib import sha256
from io import BytesIO
from urllib.parse import urlsplit

from PIL import Image, ImageDraw, ImageFont


def college_graphic(story_url, headline):
    host = urlsplit(story_url).hostname
    school, color = {
        "gostatesmen.com": ("DELTA STATE UNIVERSITY", "#00563e"),
        "mvsusports.com": ("MISSISSIPPI VALLEY STATE UNIVERSITY", "#184b36"),
    }[host]
    image = Image.new("RGB", (1200, 675), "#f5f2e8")
    draw = ImageDraw.Draw(image)

    def font(size):
        for name in ("DejaVuSans-Bold.ttf", "arialbd.ttf"):
            try:
                return ImageFont.truetype(name, size)
            except OSError:
                continue
        return ImageFont.load_default()

    draw.rectangle((0, 0, 1200, 112), fill=color)
    draw.text((64, 36), school, font=font(31), fill="white")
    words = headline.split()
    for size in (68, 58, 48, 38):
        face = font(size)
        lines = [""]
        for word in words:
            candidate = (lines[-1] + " " + word).strip()
            if lines[-1] and draw.textlength(candidate, font=face) > 1050:
                lines.append(word)
            else:
                lines[-1] = candidate
        if len(lines) * (size + 15) <= 354 and all(draw.textlength(line, font=face) <= 1050 for line in lines):
            break
    else:
        # The full headline remains in the article when it cannot fit at a legible size.
        lines = ["College athletics"]
        face, size = font(68), 68
    y = 155 + (354 - len(lines) * (size + 15)) // 2
    for line in lines:
        draw.text((64, y), line, font=face, fill="#162e26")
        y += size + 15
    draw.line((64, 563, 1136, 563), fill=color, width=3)
    draw.text((64, 586), "MISSISSIPPI DELTA REPORT", font=font(26), fill=color)
    out = BytesIO()
    image.save(out, format="PNG")
    key = sha256(story_url.encode()).hexdigest()[:20]
    return out.getvalue(), f"delta-college-{key}.png", "image/png"
