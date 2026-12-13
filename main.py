
import os
import re
import json
import base64
import subprocess
import wave
import math
import struct
from pathlib import Path

from openai import OpenAI

# ============================================================
# ANIMORA ORIGINALS — CINEMATIC PRODUCTION ENGINE
# OPEN UNTIL DAWN — EPISODE 01: THE RETURN
# ============================================================

ROOT = Path(__file__).parent
OUT = ROOT / "productions"
ASSETS = OUT / "assets"
AUDIO = OUT / "audio"
VIDEO = OUT / "video"

TEXT_MODEL = os.getenv("TEXT_MODEL", "gpt-6-luna")
IMAGE_MODEL = os.getenv("IMAGE_MODEL", "gpt-image-2.6-flare")
TTS_MODEL = os.getenv("TTS_MODEL", "gpt-4o-mini-tts")

WIDTH = 1920
HEIGHT = 1080
FPS = 24

MAX_SCENES = 14
MAX_DIALOGUE_LINES = 65
MIN_WORDS = 1000
MAX_WORDS = 1350

SERIES = "OPEN UNTIL DAWN"
EPISODE_TITLE = "THE RETURN"

client = OpenAI(
    api_key=os.environ["OPENAI_API_KEY"],
    timeout=600,
    max_retries=3
)

# Distinct voices for the characters.
VOICES = {
    "LENA": "marin",
    "MAYA": "coral",
    "DANIEL": "onyx",
    "ELIAS": "ash",
    "NARRATOR": "cedar",
    "EVELYN": "shimmer"
}

VOICE_DIRECTIONS = {
    "LENA": "Young adult woman. Natural, intelligent, emotionally guarded. "
            "Speak conversationally with restrained emotion and believable pauses.",
    "MAYA": "Young adult woman. Warm, expressive, confident and direct. "
            "Natural conversational rhythm.",
    "DANIEL": "Adult man. Calm, warm, understated, slightly mysterious. "
              "Speak naturally, never like a formal narrator.",
    "ELIAS": "Young adult man. Energetic but emotionally complicated. "
             "Natural conversational delivery.",
    "NARRATOR": "Cinematic storyteller. Warm, intimate, emotionally engaging. "
                "Avoid exaggerated trailer-announcer delivery.",
    "EVELYN": "Mature woman. Gentle, affectionate, thoughtful and reassuring."
}

CHARACTERS = """
LENA MORROW: 26-year-old woman, warm olive-brown skin, expressive dark
brown eyes, long dark wavy hair, elegant but understated appearance.
Her clothing is modern and muted. She carries grief beneath a composed exterior.

MAYA BROOKS: 24-year-old woman, deep brown skin, natural textured dark hair,
bright expressive eyes, confident posture. She works at Morrow's diner.

DANIEL REED: 31-year-old man, medium brown skin, short dark hair,
subtle stubble, thoughtful eyes, quiet presence. A regular at the diner.

ELIAS MORROW: 22-year-old man, warm brown skin, short curly dark hair,
slim build, expressive face. Lena's younger brother.

EVELYN MORROW: Lena and Elias's late mother. Mature woman with warm brown
skin and gentle eyes. Appears only in memories and flashbacks.
"""

# ============================================================
# UTILITIES
# ============================================================

def command(args):
    subprocess.run(args, check=True)


def make_directories():
    for folder in [OUT, ASSETS, AUDIO, VIDEO]:
        folder.mkdir(parents=True, exist_ok=True)


def clean_old_assets():
    for folder in [ASSETS, AUDIO, VIDEO]:
        for item in folder.iterdir():
            if item.is_file():
                item.unlink()


def word_count(script):
    words = 0
    for scene in script["scenes"]:
        for line in scene["dialogue"]:
            words += len(line["text"].split())
    return words


def safe_text(value):
    return str(value).replace("\x00", "").strip()


# ============================================================
# 1. SCREENPLAY GENERATION
# ============================================================

def create_screenplay():

    print("\n[1/5] WRITING ORIGINAL SCREENPLAY...")

    prompt = f"""
You are the head writer of ANIMORA ORIGINALS.

Write a complete, emotionally powerful, original cinematic drama episode.

SERIES: {SERIES}
EPISODE: 1
TITLE: {EPISODE_TITLE}

SERIES PREMISE:
In Bellhaven, Lena Morrow returns after the death of her mother Evelyn.
She intends to sell the family's old diner, Morrow's, but discovers
that the diner is deeply important to people in the community.

She has thirty days to decide its future.

CHARACTERS:
{CHARACTERS}

REQUIREMENTS:

1. Write 14 connected scenes.
2. The finished spoken dialogue should contain 1,100–1,250 words.
3. Target runtime: 8–10 minutes.
4. Use full character conversations, not a narration-only story.
5. Every character must have a distinct personality.
6. Give characters emotional reactions, interruptions, pauses,
   disagreements, humour and believable dialogue.
7. Do not make characters explain information they already know.
8. Give every scene a visual direction suitable for cinematic artwork.
9. Include a strong opening hook.
10. Build emotional tension gradually.
11. End with a compelling revelation or cliffhanger.
12. Keep continuity between scenes.
13. Do not rush the ending.
14. Avoid generic AI dialogue and repetitive phrases.

IMPORTANT:
This is an original series. Do not copy existing films or shows.

Return ONLY valid JSON in this structure:

{{
  "title": "THE RETURN",
  "logline": "Short episode description",
  "scenes": [
    {{
      "title": "Scene title",
      "location": "Location",
      "time": "Time of day",
      "visual_prompt": "Detailed cinematic image prompt. Describe camera
      position, lighting, environment, character placement, expressions,
      atmosphere and visual storytelling.",
      "dialogue": [
        {{
          "character": "LENA",
          "text": "Dialogue here",
          "emotion": "restrained sadness"
        }}
      ]
    }}
  ]
}}

Allowed character names:
LENA, MAYA, DANIEL, ELIAS, EVELYN, NARRATOR.

The dialogue must sound natural when spoken aloud.
"""

    response = client.responses.create(
        model=TEXT_MODEL,
        input=prompt
    )

    raw = response.output_text.strip()

    # Remove optional Markdown JSON fences.
    raw = re.sub(r"^```json\s*", "", raw)
    raw = re.sub(r"^```\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)

    script = json.loads(raw)

    if len(script["scenes"]) != MAX_SCENES:
        raise RuntimeError(
            f"Expected {MAX_SCENES} scenes; received "
            f"{len(script['scenes'])}. No production started."
        )

    words = word_count(script)

    if words < MIN_WORDS or words > MAX_WORDS:
        raise RuntimeError(
            f"Screenplay has {words} words. "
            f"Required range: {MIN_WORDS}-{MAX_WORDS}. "
            "No image or voice generation started."
        )

    lines = sum(
        len(scene["dialogue"])
        for scene in script["scenes"]
    )

    if lines > MAX_DIALOGUE_LINES:
        raise RuntimeError(
            f"Too many dialogue lines: {lines}. "
            "No voice generation started."
        )

    allowed = set(VOICES)

    for scene in script["scenes"]:
        for line in scene["dialogue"]:
            if line["character"] not in allowed:
                raise RuntimeError(
                    f"Unknown character: {line['character']}"
                )

            if len(line["text"]) > 4000:
                raise RuntimeError("Dialogue line too long.")

    (OUT / "screenplay.json").write_text(
        json.dumps(script, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    readable = []

    for scene in script["scenes"]:
        readable.append("\n\n" + "=" * 60)
        readable.append(scene["title"].upper())
        readable.append(scene["location"])
        for line in scene["dialogue"]:
            readable.append(
                f"\n{line['character']}: {line['text']}"
            )

    (OUT / "screenplay.txt").write_text(
        "\n".join(readable),
        encoding="utf-8"
    )

    print("Screenplay complete.")
    print("Words:", words)
    print("Scenes:", len(script["scenes"]))
    print("Dialogue lines:", lines)

    return script


# ============================================================
# 2. CINEMATIC IMAGE GENERATION
# ============================================================

def create_scene_images(script):

    print("\n[2/5] GENERATING CINEMATIC SCENE ARTWORK...")

    for index, scene in enumerate(script["scenes"], start=1):

        output = ASSETS / f"scene_{index:02}.png"

        print(
            f"Generating scene artwork "
            f"{index}/{MAX_SCENES}: {scene['title']}"
        )

        prompt = f"""
Create an exceptionally detailed cinematic animated film still.

SERIES: OPEN UNTIL DAWN
SCENE: {scene['title']}
LOCATION: {scene['location']}
TIME: {scene['time']}

CHARACTER REFERENCE DESCRIPTIONS:
{CHARACTERS}

SCENE DIRECTION:
{scene['visual_prompt']}

VISUAL QUALITY:

Premium cinematic stylized 3D animated drama.
Sophisticated character design.
Beautifully detailed faces and expressive eyes.
Natural skin shading and detailed hair.
Realistic fabric and clothing textures.
Physically believable cinematic lighting.
Beautiful environmental detail.
Professional film composition.
Subtle atmospheric depth.
Natural human proportions.
Emotionally readable expressions.

CAMERA:
Wide cinematic 16:9 composition.
Professional film still.
Carefully composed foreground, middle ground and background.
Characters must be positioned clearly.
No split screens.
No collages.
No storyboard panels.
No text.
No watermarks.

Maintain the established character descriptions.
Do not invent additional main characters.
The result should look like a frame from a premium animated drama film.
"""

        result = client.images.generate(
            model=IMAGE_MODEL,
            prompt=prompt,
            size="1536x864",
            quality="high",
            output_format="png"
        )

        encoded = result.data[0].b64_json

        if not encoded:
            raise RuntimeError(
                f"No image returned for scene {index}"
            )

        output.write_bytes(base64.b64decode(encoded))

    print("All scene artwork generated.")


# ============================================================
# 3. CHARACTER DIALOGUE GENERATION
# ============================================================

def create_dialogue_audio(script):

    print("\n[3/5] GENERATING CHARACTER PERFORMANCES...")

    dialogue_index = 0
    timeline = []

    for scene_index, scene in enumerate(
        script["scenes"], start=1
    ):

        for line in scene["dialogue"]:

            dialogue_index += 1

            character = line["character"]
            text = safe_text(line["text"])
            emotion = safe_text(line["emotion"])

            voice = VOICES[character]

            output = AUDIO / f"line_{dialogue_index:03}.mp3"

            print(
                f"Voice {dialogue_index}: "
                f"{character} — {emotion}"
            )

            instructions = (
                VOICE_DIRECTIONS[character]
                + f" Emotion: {emotion}. "
                + "Deliver this as a believable performance in an "
                "animated drama. Use natural pauses, varied intonation "
                "and conversational pacing. Do not sound like a robot "
                "or a newsreader. Do not add extra words."
            )

            speech = client.audio.speech.create(
                model=TTS_MODEL,
                voice=voice,
                input=text,
                instructions=instructions,
                response_format="mp3",
                speed=1.0
            )

            speech.stream_to_file(output)

            timeline.append({
                "scene": scene_index,
                "character": character,
                "text": text,
                "emotion": emotion,
                "audio": str(output)
            })

    (OUT / "dialogue_timeline.json").write_text(
        json.dumps(timeline, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    print("All dialogue recordings generated.")

    return timeline


# ============================================================
# 4. VIDEO ASSEMBLY
# ============================================================

def get_duration(path):

    result = subprocess.check_output([
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(path)
    ], text=True)

    return float(result.strip())


def srt_time(seconds):

    ms = int(seconds * 1000)

    hours = ms // 3600000
    ms %= 3600000

    minutes = ms // 60000
    ms %= 60000

    seconds_part = ms // 1000
    milliseconds = ms % 1000

    return (
        f"{hours:02}:{minutes:02}:"
        f"{seconds_part:02},{milliseconds:03}"
    )


def make_music(duration, path):

    rate = 44100

    chords = [
        (110.00, 164.81, 220.00),
        (98.00, 146.83, 196.00),
        (130.81, 164.81, 196.00),
        (110.00, 164.81, 220.00)
    ]

    frames = int(rate * duration)

    with wave.open(str(path), "wb") as output:
        output.setnchannels(2)
        output.setsampwidth(2)
        output.setframerate(rate)

        buffer = bytearray()

        for i in range(frames):

            t = i / rate

            chord = chords[
                min(int(t // 25), len(chords)-1)
            ]

            fade = min(1.0, t / 5, (duration-t) / 6)

            sample = 0

            for frequency in chord:
                sample += math.sin(
                    2 * math.pi * frequency * t
                ) * 0.018

            sample *= fade

            value = max(
                -32767,
                min(32767, int(sample * 32767))
            )

            buffer.extend(struct.pack("<hh", value, value))

            if len(buffer) >= 65536:
                output.writeframesraw(buffer)
                buffer.clear()

        if buffer:
            output.writeframesraw(buffer)


def create_video(script, timeline):

    print("\n[4/5] EDITING CINEMATIC EPISODE...")

    clips = []
    subtitles = []
    current_time = 0.0

    line_number = 0

    for scene_index, scene in enumerate(
        script["scenes"], start=1
    ):

        image = ASSETS / f"scene_{scene_index:02}.png"

        for line in scene["dialogue"]:

            line_number += 1

            audio = Path(
                timeline[line_number-1]["audio"]
            )

            duration = get_duration(audio)
            clip_duration = duration + 0.65

            clip = VIDEO / f"shot_{line_number:03}.mp4"

            print(
                f"Rendering shot {line_number}/"
                f"{len(timeline)}"
            )

            # Slow cinematic zoom and camera drift.
            zoom = (
                "zoompan="
                "z='min(zoom+0.00025,1.035)':"
                "x='iw/2-(iw/zoom/2)+2*sin(on/100)':"
                "y='ih/2-(ih/zoom/2)':"
                "d=1:s=1920x1080:fps=24"
            )

            command([
                "ffmpeg", "-y",
                "-loop", "1",
                "-i", str(image),
                "-i", str(audio),
                "-vf",
                f"scale=1920:1080:force_original_aspect_ratio=increase,"
                f"crop=1920:1080,{zoom},format=yuv420p",
                "-af", "apad=pad_dur=0.65",
                "-t", str(clip_duration),
                "-r", str(FPS),
                "-c:v", "libx264",
                "-preset", "veryfast",
                "-crf", "20",
                "-c:a", "aac",
                "-b:a", "192k",
                "-pix_fmt", "yuv420p",
                str(clip)
            ])

            clips.append(clip)

            subtitle = (
                f"{line['character']}: {line['text']}"
            )

            subtitles.append(
                f"{line_number}\n"
                f"{srt_time(current_time)} --> "
                f"{srt_time(current_time + duration)}\n"
                f"{subtitle}\n"
            )

            current_time += clip_duration

    srt_file = OUT / "episode_01_subtitles.srt"

    srt_file.write_text(
        "\n".join(subtitles),
        encoding="utf-8"
    )

    concat_file = VIDEO / "concat.txt"

    with concat_file.open("w", encoding="utf-8") as f:
        for clip in clips:
            f.write(f"file '{clip.resolve().as_posix()}'\n")

    silent_join = VIDEO / "silent_join.mp4"

    command([
        "ffmpeg", "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", str(concat_file),
        "-an",
        "-c:v", "copy",
        str(silent_join)
    ])

    music = AUDIO / "score.wav"

    make_music(current_time, music)

    raw_audio = VIDEO / "mixed_audio.m4a"

    command([
        "ffmpeg", "-y",
        "-i", str(concat_file),
        "-i", str(music),
        "-filter_complex",
        "[0:a]concat=n=" + str(len(clips)) +
        ":v=0:a=1[voices];"
        "[1:a]volume=0.22[music];"
        "[voices][music]amix=inputs=2:"
        "duration=first:dropout_transition=2[a]",
        "-map", "[a]",
        "-c:a", "aac",
        "-b:a", "192k",
        str(raw_audio)
    ])

    final = OUT / "ANIMORA_OPEN_UNTIL_DAWN_EP01.mp4"

    subtitle_filter = (
        f"subtitles={srt_file}:force_style="
        "'FontName=DejaVu Sans,FontSize=22,"
        "PrimaryColour=&H00FFFFFF,"
        "OutlineColour=&H00000000,"
        "BorderStyle=1,Outline=2,Shadow=1,"
        "Alignment=2,MarginV=45'"
    )

    command([
        "ffmpeg", "-y",
        "-i", str(silent_join),
        "-i", str(raw_audio),
        "-vf", subtitle_filter,
        "-map", "0:v",
        "-map", "1:a",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "19",
        "-c:a", "aac",
        "-b:a", "192k",
        "-movflags", "+faststart",
        "-shortest",
        str(final)
    ])

    actual_duration = get_duration(final)

    print("Final video:", final)
    print("Runtime:", round(actual_duration / 60, 2), "minutes")

    if actual_duration < 480 or actual_duration > 600:
        raise RuntimeError(
            "Final runtime is outside the 8–10 minute target. "
            "Review the screenplay and regenerate before publishing."
        )

    return final


# ============================================================
# 5. TELEGRAM DELIVERY
# ============================================================

def telegram_delivery(video):

    print("\n[5/5] DELIVERING EPISODE...")

    token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    channel = os.getenv("TELEGRAM_CHANNEL_ID", "")

    if not token or not channel:
        print("Telegram not configured. Artifact will be saved.")
        return

    import requests

    if video.stat().st_size > 49 * 1024 * 1024:
        print("Video is larger than Telegram bot upload limit.")
        print("Use the GitHub Actions artifact instead.")
        return

    endpoint = (
        f"https://api.telegram.org/bot{token}/sendDocument"
    )

    with video.open("rb") as file:
        response = requests.post(
            endpoint,
            data={
                "chat_id": channel,
                "caption": (
                    "ANIMORA ORIGINALS\n"
                    "OPEN UNTIL DAWN — EPISODE 01: THE RETURN"
                )
            },
            files={
                "document": (
                    video.name,
                    file,
                    "video/mp4"
                )
            },
            timeout=300
        )

    response.raise_for_status()

    print("Telegram delivery successful.")


# ============================================================
# MAIN
# ============================================================

def main():

    print("=" * 65)
    print("ANIMORA ORIGINALS")
    print("CINEMATIC PRODUCTION ENGINE")
    print("=" * 65)

    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY is missing.")

    for tool in ["ffmpeg", "ffprobe"]:
        if subprocess.run(
            ["which", tool],
            capture_output=True
        ).returncode != 0:
            raise RuntimeError(f"{tool} is not installed.")

    make_directories()
    clean_old_assets()

    script = create_screenplay()

    create_scene_images(script)

    timeline = create_dialogue_audio(script)

    video = create_video(script, timeline)

    telegram_delivery(video)

    print("\n" + "=" * 65)
    print("ANIMORA EPISODE PRODUCTION COMPLETE")
    print(video)
    print("=" * 65)


if __name__ == "__main__":
    main()
