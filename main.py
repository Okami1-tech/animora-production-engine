import os
import re
import sys
import math
import wave
import struct
import random
import shutil
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).parent
OUT = ROOT / "productions"
WORK = OUT / "working"
W, H = 1280, 720
FPS = 24

EPISODE = 1
try:
    EPISODE = int(os.getenv("EPISODE_NUMBER", "1"))
except ValueError:
    pass

TITLE = "THE RETURN"
SERIES = "OPEN UNTIL DAWN"

SCENES = [
    {
        "place": "BELLEHAVEN — EVENING",
        "speaker": "NARRATOR",
        "voice": "en-us+m3",
        "line": "In Bellhaven, some doors close quietly. Others wait years for someone to come home.",
        "mood": "coast",
        "people": ["LENA"]
    },
    {
        "place": "MORROW'S DINER — OUTSIDE",
        "speaker": "LENA",
        "voice": "en-us+f3",
        "line": "Thirty days. That's all I need. Sell the place, settle everything, and leave.",
        "mood": "street",
        "people": ["LENA"]
    },
    {
        "place": "MORROW'S DINER — INSIDE",
        "speaker": "MAYA",
        "voice": "en-us+f4",
        "line": "You really came back. I wasn't sure you would.",
        "mood": "diner",
        "people": ["MAYA", "LENA"]
    },
    {
        "place": "MORROW'S DINER — COUNTER",
        "speaker": "LENA",
        "voice": "en-us+f3",
        "line": "I didn't come back to stay, Maya. I'm only here to handle the paperwork.",
        "mood": "diner",
        "people": ["LENA", "MAYA"]
    },
    {
        "place": "THE EMPTY TABLE",
        "speaker": "DANIEL",
        "voice": "en-us+m2",
        "line": "Your mother used to leave that table open every night.",
        "mood": "diner",
        "people": ["DANIEL"]
    },
    {
        "place": "THE EMPTY TABLE",
        "speaker": "LENA",
        "voice": "en-us+f3",
        "line": "Why? Nobody has sat there since I was a child.",
        "mood": "diner",
        "people": ["LENA", "DANIEL"]
    },
    {
        "place": "MORROW'S DINER — WINDOW",
        "speaker": "DANIEL",
        "voice": "en-us+m2",
        "line": "Because sometimes someone needs a place before they know how to ask for one.",
        "mood": "rain",
        "people": ["DANIEL"]
    },
    {
        "place": "MORROW'S DINER — BACK ROOM",
        "speaker": "LENA",
        "voice": "en-us+f3",
        "line": "She never told me any of this. Not once.",
        "mood": "room",
        "people": ["LENA"]
    },
    {
        "place": "THE OLD LETTER",
        "speaker": "NARRATOR",
        "voice": "en-us+m3",
        "line": "That night, Lena found a letter hidden beneath her mother's old recipe book.",
        "mood": "room",
        "people": ["LENA"]
    },
    {
        "place": "THE OLD LETTER",
        "speaker": "LENA",
        "voice": "en-us+f3",
        "line": "My darling girl. If you're reading this, perhaps you've finally come home.",
        "mood": "room",
        "people": ["LENA"]
    },
    {
        "place": "MORROW'S DINER — BEFORE DAWN",
        "speaker": "LENA",
        "voice": "en-us+f3",
        "line": "Thirty days. Maybe I should spend them listening before I decide.",
        "mood": "dawn",
        "people": ["LENA"]
    },
    {
        "place": "MORROW'S DINER — SUNRISE",
        "speaker": "NARRATOR",
        "voice": "en-us+m3",
        "line": "She had come to close a chapter. She had no idea how many lives were waiting inside it.",
        "mood": "dawn",
        "people": ["LENA"]
    }
]

CHARACTERS = {
    "LENA": {"skin": (184, 119, 91), "hair": (35, 25, 25), "coat": (91, 45, 70)},
    "MAYA": {"skin": (126, 78, 58), "hair": (25, 20, 22), "coat": (50, 100, 103)},
    "DANIEL": {"skin": (191, 139, 106), "hair": (37, 32, 29), "coat": (48, 60, 83)}
}

PALETTES = {
    "coast": ((14, 27, 49), (65, 73, 94)),
    "street": ((19, 24, 39), (91, 57, 54)),
    "diner": ((37, 30, 34), (113, 72, 48)),
    "rain": ((18, 29, 45), (52, 65, 83)),
    "room": ((28, 25, 35), (91, 67, 57)),
    "dawn": ((38, 35, 60), (190, 111, 77))
}


def run(cmd):
    subprocess.run(cmd, check=True)


def font(size, bold=False):
    paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf"
    ]
    for p in paths:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def gradient(top, bottom):
    img = Image.new("RGB", (W, H))
    pix = img.load()
    for y in range(H):
        t = y / H
        c = tuple(int(top[i] * (1-t) + bottom[i] * t) for i in range(3))
        for x in range(W):
            pix[x, y] = c
    return img


def wrap(draw, text, f, max_width):
    words = text.split()
    lines, current = [], ""
    for word in words:
        test = (current + " " + word).strip()
        if draw.textbbox((0, 0), test, font=f)[2] <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def draw_person(draw, name, x, y, scale=1.0, facing=1):
    c = CHARACTERS[name]
    head = int(72 * scale)
    body = int(205 * scale)

    # Body and shoulders
    draw.rounded_rectangle(
        (x-head, y+head, x+head, y+head+body),
        radius=int(35*scale), fill=c["coat"]
    )

    # Neck
    draw.rectangle(
        (x-int(17*scale), y+int(42*scale),
         x+int(17*scale), y+int(90*scale)),
        fill=c["skin"]
    )

    # Face
    draw.ellipse(
        (x-head//2, y-head, x+head//2, y+head//2),
        fill=c["skin"]
    )

    # Hair
    draw.pieslice(
        (x-head//2-3, y-head-8, x+head//2+3, y+head//2),
        180, 360, fill=c["hair"]
    )

    # Eyes
    eye_y = y-int(5*scale)
    eye_x = x + int(13*scale*facing)
    draw.ellipse(
        (eye_x-4, eye_y-3, eye_x+4, eye_y+4),
        fill=(25, 22, 25)
    )

    # Small highlight
    draw.ellipse(
        (eye_x-2, eye_y-2, eye_x, eye_y),
        fill=(255, 235, 220)
    )


def draw_background(img, mood):
    d = ImageDraw.Draw(img, "RGBA")

    if mood in ("coast", "street", "rain"):
        # Distant city silhouettes
        for i in range(12):
            x = i * 115 - 20
            height = 120 + (i * 47 % 180)
            d.rectangle(
                (x, 470-height, x+75, 470),
                fill=(8, 13, 25, 180)
            )
            for wy in range(470-height+20, 450, 35):
                d.rectangle((x+15, wy, x+23, wy+10),
                            fill=(235, 170, 104, 100))

    if mood in ("diner", "rain"):
        # Diner window and counter
        d.rounded_rectangle(
            (80, 90, 1200, 510),
            radius=12, fill=(15, 20, 30, 130),
            outline=(211, 151, 94, 220), width=5
        )
        d.rectangle((100, 420, 1180, 500),
                    fill=(89, 48, 39, 255))
        d.line((100, 420, 1180, 420),
               fill=(231, 178, 116, 255), width=5)

    if mood == "room":
        d.rectangle((90, 100, 1190, 570),
                    fill=(45, 35, 37, 180))
        d.rectangle((180, 150, 460, 470),
                    fill=(20, 29, 42, 220))
        d.rectangle((185, 155, 455, 465),
                    outline=(194, 147, 100, 255), width=7)

    if mood == "dawn":
        d.ellipse((850, 95, 1080, 325),
                  fill=(255, 190, 119, 170))
        d.rectangle((0, 520, W, H),
                    fill=(25, 25, 43, 130))


def make_scene(index, scene):
    top, bottom = PALETTES[scene["mood"]]
    img = gradient(top, bottom)
    draw_background(img, scene["mood"])
    d = ImageDraw.Draw(img, "RGBA")

    # Cinematic dark vignette
    d.rectangle((0, 0, W, 68), fill=(0, 0, 0, 100))
    d.text((55, 22), SERIES, font=font(22, True),
           fill=(244, 220, 195, 255))
    d.text((W-450, 25), f"EPISODE 01  •  SCENE {index+1:02}",
           font=font(17), fill=(230, 210, 190, 230))

    # Scene title
    d.text((65, 90), scene["place"], font=font(25, True),
           fill=(245, 205, 160, 255))

    people = scene["people"]
    positions = {
        1: [(W//2, 270)],
        2: [(W//2, 270)],
        3: [(430, 260), (850, 260)]
    }
    slots = positions[len(people)]
    for person, (x, y) in zip(people, slots):
        draw_person(d, person, x, y, 1.35)

    # Empty table / letter props
    if scene["mood"] == "diner":
        d.rounded_rectangle((430, 475, 850, 525),
                            radius=8, fill=(95, 52, 39, 255))
        d.rectangle((470, 520, 485, 610), fill=(55, 35, 32, 255))
        d.rectangle((795, 520, 810, 610), fill=(55, 35, 32, 255))

    if "LETTER" in scene["place"]:
        d.rounded_rectangle((500, 430, 780, 535),
                            radius=8, fill=(232, 213, 175, 255))
        d.text((535, 455), "MY DARLING GIRL",
               font=font(20, True), fill=(83, 55, 44, 255))

    # Lower cinematic caption panel
    d.rectangle((0, 610, W, H), fill=(5, 7, 14, 210))
    d.text((55, 628), scene["speaker"],
           font=font(18, True), fill=(238, 174, 111, 255))

    lines = wrap(d, scene["line"], font(25), 1120)
    for n, line in enumerate(lines[:2]):
        d.text((55, 660 + n*31), line,
               font=font(25), fill=(255, 250, 242, 255))

    path = WORK / f"scene_{index:02}.png"
    img.save(path)
    return path


def make_ambient(path, seconds):
    rate = 22050
    frames = int(rate * seconds)
    with wave.open(str(path), "w") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        chunk = []
        for i in range(frames):
            t = i / rate
            envelope = 0.5 + 0.5 * math.sin(2 * math.pi * t / 13)
            sample = (
                math.sin(2 * math.pi * 55 * t) * 0.018 +
                math.sin(2 * math.pi * 82.4 * t) * 0.009
            ) * envelope
            chunk.append(struct.pack("<h", int(sample * 32767)))
        f.writeframes(b"".join(chunk))


def audio_for(scene, index):
    path = WORK / f"voice_{index:02}.wav"
    run([
        "espeak-ng",
        "-v", scene["voice"],
        "-s", "145",
        "-p", "48",
        "-a", "170",
        "-w", str(path),
        scene["line"]
    ])
    with wave.open(str(path), "rb") as f:
        duration = f.getnframes() / f.getframerate()
    return path, duration


def timestamp(seconds):
    ms = int(seconds * 1000)
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def create_episode():
    OUT.mkdir(exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)

    for p in WORK.iterdir():
        if p.is_file():
            p.unlink()

    print("ANIMORA ZERO-COST ENGINE")
    print("Creating episode:", TITLE)

    clips = []
    subtitles = []
    clock = 0.0

    for i, scene in enumerate(SCENES):
        print(f"Creating scene {i+1}/{len(SCENES)}")

        image = make_scene(i, scene)
        voice, voice_duration = audio_for(scene, i)
        duration = max(6.0, voice_duration + 2.0)

        ambient = WORK / f"ambient_{i:02}.wav"
        make_ambient(ambient, duration)

        clip = WORK / f"clip_{i:02}.mp4"

        run([
            "ffmpeg", "-y",
            "-loop", "1", "-framerate", str(FPS), "-i", str(image),
            "-i", str(voice),
            "-i", str(ambient),
            "-filter_complex",
            "[1:a]apad=pad_dur=3[voice];"
            "[2:a]volume=0.12[amb];"
            "[voice][amb]amix=inputs=2:duration=longest:dropout_transition=0[a]",
            "-map", "0:v", "-map", "[a]",
            "-vf",
            "scale=1280:720,"
            "zoompan=z='min(zoom+0.00035,1.045)':"
            "d=1:s=1280x720:fps=24,"
            "format=yuv420p",
            "-t", str(duration),
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-crf", "25",
            "-c:a", "aac",
            "-b:a", "128k",
            "-pix_fmt", "yuv420p",
            str(clip)
        ])

        clips.append(clip)
        subtitles.append(
            f"{i+1}\n{timestamp(clock)} --> {timestamp(clock+duration)}\n"
            f"{scene['speaker']}: {scene['line']}\n"
        )
        clock += duration

    list_file = WORK / "concat.txt"
    with open(list_file, "w", encoding="utf-8") as f:
        for clip in clips:
            f.write(f"file '{clip.as_posix()}'\n")

    joined = WORK / "joined.mp4"
    run([
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0",
        "-i", str(list_file),
        "-c", "copy",
        str(joined)
    ])

    srt = OUT / "episode_01_subtitles.srt"
    srt.write_text("\n".join(subtitles), encoding="utf-8")

    final = OUT / "ANIMORA_OPEN_UNTIL_DAWN_EP01.mp4"
    subtitle_filter = (
        f"subtitles={srt}:force_style="
        "'FontName=DejaVu Sans,FontSize=20,"
        "PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
        "BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV=25'"
    )

    run([
        "ffmpeg", "-y",
        "-i", str(joined),
        "-vf", subtitle_filter,
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-crf", "24",
        "-c:a", "copy",
        "-movflags", "+faststart",
        str(final)
    ])

    (OUT / "episode_01_script.txt").write_text(
        SERIES + " — " + TITLE + "\n\n" +
        "\n\n".join(
            f"{s['speaker']}: {s['line']}" for s in SCENES
        ),
        encoding="utf-8"
    )

    print("VIDEO COMPLETE:", final)
    print("DURATION:", round(clock, 1), "seconds")

    return final


def telegram_upload(video):
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    channel = os.getenv("TELEGRAM_CHANNEL_ID", "").strip()

    if not token or not channel:
        print("Telegram secrets not configured. Skipping Telegram upload.")
        return

    import requests

    size = video.stat().st_size
    if size > 49 * 1024 * 1024:
        print("Video exceeds the bot upload safety limit. Use GitHub artifact.")
        return

    url = f"https://api.telegram.org/bot{token}/sendDocument"
    with video.open("rb") as f:
        response = requests.post(
            url,
            data={"chat_id": channel,
                  "caption": "ANIMORA ORIGINALS — OPEN UNTIL DAWN"},
            files={"document": (video.name, f, "video/mp4")},
            timeout=300
        )
    response.raise_for_status()
    print("Telegram upload completed.")


if __name__ == "__main__":
    if shutil.which("ffmpeg") is None:
        raise SystemExit("FFmpeg is missing.")
    if shutil.which("espeak-ng") is None:
        raise SystemExit("eSpeak NG is missing.")

    video = create_episode()
    telegram_upload(video)
