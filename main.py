
import os
import re
import json
import base64
import shutil
import subprocess
from pathlib import Path

import requests
from openai import OpenAI


# ============================================================
# ANIMORA ORIGINALS — CINEMATIC PRODUCTION ENGINE
# OPEN UNTIL DAWN — EPISODE 1: THE RETURN
# ============================================================

ROOT = Path(__file__).parent
OUT = ROOT / "productions"
ASSETS = OUT / "assets"
FRAMES = ASSETS / "scenes"
AUDIO = ASSETS / "audio"
CLIPS = ASSETS / "clips"

TEXT_MODEL = os.getenv("OPENAI_TEXT_MODEL", "gpt-6-luna")
IMAGE_MODEL = os.getenv("OPENAI_IMAGE_MODEL", "gpt-image-2.6-flare")
TTS_MODEL = os.getenv("OPENAI_TTS_MODEL", "gpt-4o-mini-tts")

WIDTH = 1920
HEIGHT = 1080
FPS = 24

MIN_SCENES = 10
MAX_SCENES = 16

MIN_WORDS = 1000
MAX_WORDS = 1500

MIN_RUNTIME = 480
MAX_RUNTIME = 600

TELEGRAM_LIMIT = 49 * 1024 * 1024

CHARACTERS = {
    "LENA": {
        "voice": "marin",
        "description": (
            "A 26-year-old woman with warm brown skin, expressive dark "
            "eyes, shoulder-length natural dark hair, and a thoughtful face."
        ),
        "direction": "Natural, emotionally expressive young adult woman."
    },
    "DANIEL": {
        "voice": "onyx",
        "description": (
            "A 31-year-old man with dark skin, short neat black hair, "
            "a trimmed beard, and a calm, thoughtful expression."
        ),
        "direction": "Warm, grounded adult male voice, restrained emotion."
    },
    "MAYA": {
        "voice": "coral",
        "description": (
            "A 24-year-old woman with deep brown skin, natural curly "
            "dark hair, bright eyes, and an expressive face."
        ),
        "direction": "Confident, lively adult female voice."
    },
    "ELIAS": {
        "voice": "ash",
        "description": (
            "A 22-year-old man with medium-dark skin, short textured "
            "black hair, and a youthful expressive face."
        ),
        "direction": "Young adult male voice, conversational and sincere."
    },
    "EVELYN": {
        "voice": "shimmer",
        "description": (
            "A woman in her late fifties with warm brown skin, gentle "
            "eyes, and elegant natural dark hair with subtle grey."
        ),
        "direction": "Mature, gentle female voice, tender and reassuring."
    }
}

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


# ============================================================
# UTILITIES
# ============================================================

def run(command):
    subprocess.run(
        command,
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )


def prepare_directories():
    if OUT.exists():
        shutil.rmtree(OUT)

    for folder in [FRAMES, AUDIO, CLIPS]:
        folder.mkdir(parents=True, exist_ok=True)


def check_environment():
    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY is missing.")

    if shutil.which("ffmpeg") is None:
        raise RuntimeError("FFmpeg is not installed.")

    if shutil.which("ffprobe") is None:
        raise RuntimeError("FFprobe is not installed.")

    print("Environment checks passed.")


def word_count(script):
    return sum(
        len(line.get("text", "").split())
        for scene in script["scenes"]
        for line in scene["dialogue"]
    )


def clean_json(text):
    text = text.strip()

    text = re.sub(
        r"^```(?:json)?\s*",
        "",
        text,
        flags=re.IGNORECASE
    )

    text = re.sub(r"\s*```$", "", text)

    start = text.find("{")
    end = text.rfind("}")

    if start == -1 or end == -1:
        raise ValueError("The screenplay response did not contain JSON.")

    return json.loads(text[start:end + 1])


def validate_screenplay(script):
    if not isinstance(script.get("scenes"), list):
        raise RuntimeError("Screenplay has no valid scenes.")

    count = len(script["scenes"])

    if not MIN_SCENES <= count <= MAX_SCENES:
        raise RuntimeError(
            f"Invalid scene count: {count}. "
            f"Expected {MIN_SCENES}–{MAX_SCENES}."
        )

    for index, scene in enumerate(script["scenes"], 1):
        if not isinstance(scene.get("dialogue"), list):
            raise RuntimeError(f"Scene {index} has invalid dialogue.")

        if len(scene["dialogue"]) < 2:
            raise RuntimeError(
                f"Scene {index} needs at least two dialogue lines."
            )

        for line in scene["dialogue"]:
            character = line.get("character", "").upper()

            if character not in CHARACTERS:
                raise RuntimeError(
                    f"Unknown character in scene {index}: {character}"
                )

            if not line.get("text", "").strip():
                raise RuntimeError(
                    f"Empty dialogue in scene {index}."
                )

            line["character"] = character

    return script


# ============================================================
# 1. SCREENPLAY GENERATION
# ============================================================

def create_screenplay():
    print("\n[1/5] WRITING SCREENPLAY...")

    prompt = """
You are the head writer of a world-class cinematic animated drama studio.

Create a complete, emotionally compelling screenplay for:

SERIES: OPEN UNTIL DAWN
EPISODE 1: THE RETURN
GENRE: Human drama, family, relationships, secrets and ambition.
SETTING: Bellhaven, a fictional coastal city.
MAIN LOCATION: Morrow's, an old family diner.

STORY:

Lena Morrow, 26, returns to Bellhaven after the death of her mother,
Evelyn. She intends to sell the old family diner, Morrow's.

But the diner is deeply connected to the lives of the people around it.
Daniel, Maya and Elias each have their own relationship with the place.

As Lena discovers old memories, letters and uncomfortable truths,
she begins questioning whether leaving is really what she wants.

She has 30 days to decide what to do with the diner.

CHARACTERS:

LENA: 26, the daughter returning home.
DANIEL: 31, thoughtful and quietly dependable.
MAYA: 24, confident and emotionally perceptive.
ELIAS: 22, connected to the Morrow family.
EVELYN: Lena's late mother, appearing through memories and letters.

PRODUCTION REQUIREMENTS:

1. Write between 10 and 16 scenes.
2. Target 1,100–1,300 spoken words.
3. Suitable for an 8–10 minute episode.
4. Use substantial natural conversations, not narration-only storytelling.
5. Every scene must move the story forward.
6. Give every character a distinct personality and voice.
7. Dialogue must sound natural, not like an essay.
8. Include pauses, interruptions and emotional reactions.
9. Do not rush emotional moments.
10. Do not resolve the entire series conflict in episode one.
11. Include a compelling opening and an ending that makes viewers
    want episode two.
12. No narrator.
13. Do not introduce additional speaking characters.
14. Keep character appearances consistent.

Return ONLY valid JSON in this exact structure:

{
  "title": "The Return",
  "series": "Open Until Dawn",
  "episode": 1,
  "logline": "One sentence",
  "scenes": [
    {
      "location": "Location",
      "time": "Morning, afternoon, evening or night",
      "visual": "Detailed cinematic visual description.",
      "camera": "Specific cinematic camera direction.",
      "mood": "Emotional mood",
      "dialogue": [
        {
          "character": "LENA",
          "text": "Full spoken dialogue.",
          "emotion": "Emotional delivery direction"
        }
      ]
    }
  ]
}

Use only these speaking character names:
LENA, DANIEL, MAYA, ELIAS, EVELYN.

Do not return Markdown or explanations.
"""

    response = client.responses.create(
        model=TEXT_MODEL,
        input=prompt
    )

    script = clean_json(response.output_text)
    script = validate_screenplay(script)

    words = word_count(script)

    # Automatically expand short screenplays.
    if words < MIN_WORDS:
        print(
            f"Screenplay has {words} words. "
            "Expanding dialogue before production..."
        )

        expansion_prompt = f"""
You are a professional cinematic screenplay editor.

Expand this screenplay to between 1,100 and 1,300 spoken words.

CURRENT WORD COUNT: {words}

IMPORTANT:
- Preserve the existing story and plot.
- Keep all existing characters.
- Keep the existing scene count.
- Expand conversations naturally.
- Add meaningful emotional exchanges and realistic reactions.
- Give characters distinct voices.
- Do not use repetitive filler.
- Do not add a narrator.
- Do not introduce new characters.
- Do not change the ending.
- Keep the exact JSON structure.
- Return ONLY valid JSON.

SCREENPLAY:
{json.dumps(script, ensure_ascii=False)}
"""

        expanded = client.responses.create(
            model=TEXT_MODEL,
            input=expansion_prompt
        )

        script = clean_json(expanded.output_text)
        script = validate_screenplay(script)
        words = word_count(script)

        print(f"Expanded screenplay: {words} spoken words.")

    if not MIN_WORDS <= words <= MAX_WORDS:
        raise RuntimeError(
            f"Screenplay contains {words} words after expansion. "
            f"Expected {MIN_WORDS}–{MAX_WORDS}. "
            "No images or voices have been generated."
        )

    with open(
        OUT / "screenplay.json",
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(
            script,
            file,
            indent=2,
            ensure_ascii=False
        )

    print(f"Screenplay accepted: {len(script['scenes'])} scenes.")
    print(f"Spoken words: {words}")

    return script


# ============================================================
# 2. CINEMATIC SCENE IMAGES
# ============================================================

def create_scene_images(script):
    print("\n[2/5] GENERATING CINEMATIC SCENES...")

    image_paths = []

    character_reference = "\n".join(
        f"{name}: {info['description']}"
        for name, info in CHARACTERS.items()
    )

    for index, scene in enumerate(script["scenes"], 1):
        print(f"Generating scene {index}/{len(script['scenes'])}...")

        prompt = f"""
Create a premium cinematic 3D animated film frame.

FILM: OPEN UNTIL DAWN — THE RETURN
SCENE: {index}

VISUAL DIRECTION:
{scene['visual']}

LOCATION: {scene['location']}
TIME: {scene['time']}
MOOD: {scene['mood']}

CHARACTER APPEARANCE REFERENCE:
{character_reference}

ART DIRECTION:
High-end theatrical animated drama.
Beautiful cinematic lighting.
Detailed environments and realistic materials.
Expressive faces and believable body language.
Natural proportions.
Carefully composed cinematic framing.
Professional feature-film quality.

CAMERA:
{scene.get('camera', 'Cinematic medium-wide composition.')}

CONTINUITY:
Characters must retain their established facial features,
skin tones, hairstyles and ages throughout the film.

Do not add text, subtitles, logos or watermarks.
Landscape 16:9 composition.
"""

        result = client.images.generate(
            model=IMAGE_MODEL,
            prompt=prompt,
            size="1536x864",
            quality="high",
            output_format="png",
            n=1
        )

        image_bytes = base64.b64decode(
            result.data[0].b64_json
        )

        path = FRAMES / f"scene_{index:02d}.png"
        path.write_bytes(image_bytes)

        image_paths.append(path)

    return image_paths


# ============================================================
# 3. CHARACTER VOICES
# ============================================================

def create_dialogue_audio(script):
    print("\n[3/5] GENERATING CHARACTER VOICES...")

    audio_items = []
    line_number = 0

    for scene_index, scene in enumerate(script["scenes"], 1):
        for line in scene["dialogue"]:
            line_number += 1

            character = line["character"]
            details = CHARACTERS[character]

            print(
                f"Voice {line_number}: "
                f"{character} — scene {scene_index}"
            )

            response = client.audio.speech.create(
                model=TTS_MODEL,
                voice=details["voice"],
                input=line["text"],
                instructions=(
                    f"{details['direction']} "
                    f"Emotional direction: "
                    f"{line.get('emotion', 'Natural')}. "
                    "Speak naturally, with realistic pacing and clear "
                    "pronunciation. Avoid robotic delivery. "
                    "Do not read stage directions."
                ),
                response_format="mp3",
                speed=1.0
            )

            path = AUDIO / f"line_{line_number:03d}.mp3"
            response.stream_to_file(path)

            audio_items.append({
                "scene": scene_index,
                "character": character,
                "text": line["text"],
                "audio": path
            })

    return audio_items


# ============================================================
# 4. VIDEO ASSEMBLY
# ============================================================

def get_audio_duration(path):
    result = subprocess.run(
        [
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(path)
        ],
        capture_output=True,
        text=True,
        check=True
    )

    return float(result.stdout.strip())


def seconds_to_srt(seconds):
    milliseconds = int(round(seconds * 1000))

    hours = milliseconds // 3600000
    milliseconds %= 3600000

    minutes = milliseconds // 60000
    milliseconds %= 60000

    secs = milliseconds // 1000
    milliseconds %= 1000

    return (
        f"{hours:02d}:{minutes:02d}:{secs:02d},"
        f"{milliseconds:03d}"
    )


def create_video(script, image_paths, audio_items):
    print("\n[4/5] ASSEMBLING CINEMATIC EPISODE...")

    clips = []
    subtitles = []
    timeline = 0.0

    for index, item in enumerate(audio_items, 1):
        scene_number = item["scene"]
        image_path = image_paths[scene_number - 1]
        audio_path = item["audio"]

        duration = get_audio_duration(audio_path)
        clip_path = CLIPS / f"clip_{index:03d}.mp4"

        frames = max(1, int(duration * FPS))

        zoom_filter = (
            "scale=2200:1238,"
            "zoompan=z='min(zoom+0.00035,1.08)':"
            "x='iw/2-(iw/zoom/2)':"
            "y='ih/2-(ih/zoom/2)':"
            f"d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS},"
            "format=yuv420p"
        )

        run([
            "ffmpeg", "-y",
            "-loop", "1",
            "-i", str(image_path),
            "-i", str(audio_path),
            "-vf", zoom_filter,
            "-t", str(duration),
            "-r", str(FPS),
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "20",
            "-c:a", "aac",
            "-b:a", "160k",
            "-ar", "44100",
            "-ac", "2",
            "-shortest",
            str(clip_path)
        ])

        clips.append(clip_path)

        start = timeline
        end = timeline + duration

        subtitles.append(
            f"{len(subtitles) + 1}\n"
            f"{seconds_to_srt(start)} --> "
            f"{seconds_to_srt(end)}\n"
            f"{item['character']}: {item['text']}\n"
        )

        timeline = end

        print(f"Rendered clip {index}/{len(audio_items)}")

    concat_file = ASSETS / "concat.txt"

    with open(concat_file, "w", encoding="utf-8") as file:
        for clip in clips:
            safe_path = str(clip.resolve()).replace("'", "'\\''")
            file.write(f"file '{safe_path}'\n")

    subtitle_file = OUT / "subtitles.srt"

    subtitle_file.write_text(
        "\n".join(subtitles),
        encoding="utf-8"
    )

    raw_video = OUT / "episode_raw.mp4"

    run([
        "ffmpeg", "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", str(concat_file),
        "-c", "copy",
        str(raw_video)
    ])

    final_video = OUT / "OPEN_UNTIL_DAWN_EPISODE_01.mp4"

    subtitle_path = str(subtitle_file.resolve())
    subtitle_path = subtitle_path.replace("\\", "/")
    subtitle_path = subtitle_path.replace(":", r"\:")
    subtitle_path = subtitle_path.replace("'", r"\'")

    subtitle_filter = (
        f"subtitles='{subtitle_path}':"
        "force_style='FontName=DejaVu Sans,"
        "FontSize=20,PrimaryColour=&H00FFFFFF,"
        "OutlineColour=&H80000000,BorderStyle=1,"
        "Outline=2,Shadow=1,Alignment=2,MarginV=45'"
    )

    run([
        "ffmpeg", "-y",
        "-i", str(raw_video),
        "-f", "lavfi",
        "-i", "sine=frequency=110:sample_rate=44100",
        "-filter_complex",
        (
            "[1:a]lowpass=f=250,volume=0.025,"
            "afade=t=in:st=0:d=5,"
            "afade=t=out:st=470:d=10[music];"
            "[0:a]volume=1.0[dialogue];"
            "[dialogue][music]amix=inputs=2:"
            "duration=first:dropout_transition=2[audio]"
        ),
        "-vf", subtitle_filter,
        "-map", "0:v",
        "-map", "[audio]",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "21",
        "-c:a", "aac",
        "-b:a", "192k",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        str(final_video)
    ])

    duration = get_audio_duration(final_video)

    if not MIN_RUNTIME <= duration <= MAX_RUNTIME:
        raise RuntimeError(
            f"Final runtime is {duration / 60:.2f} minutes. "
            "The target is 8–10 minutes. "
            "Review the screenplay before producing another paid run."
        )

    print(f"Final runtime: {duration / 60:.2f} minutes.")

    return final_video


# ============================================================
# 5. TELEGRAM DELIVERY
# ============================================================

def send_to_telegram(video_path):
    print("\n[5/5] DELIVERING EPISODE...")

    token = os.getenv("TELEGRAM_BOT_TOKEN")
    channel = os.getenv("TELEGRAM_CHANNEL_ID")

    if not token or not channel:
        print("Telegram secrets missing. Video remains in artifact.")
        return

    if video_path.stat().st_size > TELEGRAM_LIMIT:
        print(
            "Video exceeds the configured Telegram upload limit. "
            "It will remain in GitHub artifacts."
        )
        return

    url = f"https://api.telegram.org/bot{token}/sendVideo"

    with open(video_path, "rb") as video:
        response = requests.post(
            url,
            data={
                "chat_id": channel,
                "caption": (
                    "ANIMORA ORIGINALS\n"
                    "OPEN UNTIL DAWN — EPISODE 1\n"
                    "THE RETURN"
                ),
                "supports_streaming": "true"
            },
            files={
                "video": (
                    video_path.name,
                    video,
                    "video/mp4"
                )
            },
            timeout=600
        )

    if not response.ok:
        raise RuntimeError(
            f"Telegram delivery failed: {response.text}"
        )

    print("Episode successfully delivered to Telegram.")


# ============================================================
# MAIN
# ============================================================

def main():
    print("=" * 55)
    print("ANIMORA ORIGINALS")
    print("CINEMATIC PRODUCTION ENGINE")
    print("=" * 55)

    check_environment()
    prepare_directories()

    script = create_screenplay()

    print("\nSCREENPLAY APPROVED")
    print(f"Scenes: {len(script['scenes'])}")
    print(f"Spoken words: {word_count(script)}")
    print(f"Image model: {IMAGE_MODEL}")
    print(f"Voice model: {TTS_MODEL}")

    print("\nPaid image and audio generation is starting.")

    images = create_scene_images(script)
    audio = create_dialogue_audio(script)

    video = create_video(script, images, audio)

    send_to_telegram(video)

    print("\n" + "=" * 55)
    print("ANIMORA PRODUCTION COMPLETE")
    print(f"VIDEO: {video}")
    print("=" * 55)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("\nPRODUCTION FAILED")
        print(str(error))
        raise
