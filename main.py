
import os
import re
import json
import time
import base64
import shutil
import subprocess
from pathlib import Path

import requests
from openai import OpenAI

OUT = Path("productions")
OUT.mkdir(exist_ok=True)

API_KEY = os.getenv("OPENAI_API_KEY", "")
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
CHANNEL_ID = os.getenv("TELEGRAM_CHANNEL_ID", "-1005692701707")

TEXT_MODEL = os.getenv("OPENAI_TEXT_MODEL", "gpt-6-luna")
IMAGE_MODEL = os.getenv("OPENAI_IMAGE_MODEL", "gpt-image-2.6-flare")
VIDEO_MODEL = os.getenv("OPENAI_VIDEO_MODEL", "sora-2")
TTS_MODEL = os.getenv("OPENAI_TTS_MODEL", "gpt-4o-mini-tts")

PAID_OK = os.getenv("ALLOW_PAID_GENERATION", "false").lower() == "true"
MODE = os.getenv("ANIMORA_MODE", "script")
EPISODE = os.getenv("EPISODE_NUMBER", "1")
MAX_SHOTS = min(max(int(os.getenv("MAX_SHOTS", "2")), 1), 30)

BIBLE = """
OPEN UNTIL DAWN
Some people come in looking for a meal.
Others come in because they have nowhere else to go.

Bellhaven is a fictional coastal city.
Morrow's is an old family diner.

Lena Morrow, 26, returns after her mother Evelyn dies.
She plans to sell the diner but discovers its importance
to the community. She has 30 days to decide.

Daniel Reed, 31: quiet diner regular.
Maya Brooks, 24: outspoken waitress.
Elias Morrow, 22: Lena's younger brother.
Evelyn Morrow: deceased mother, present through memories.

Original cinematic 3D animated human drama.
Global English-speaking audience.
Natural dialogue, expressive performances,
consistent character designs and cinematic lighting.
"""

def log(message):
    print("[ANIMORA]", message, flush=True)

def command(args):
    log("Running: " + " ".join(map(str, args)))
    subprocess.run(args, check=True)

def client():
    if not PAID_OK:
        raise RuntimeError(
            "Paid generation is disabled. Enable the confirmation "
            "in the GitHub Actions workflow only after checking billing."
        )
    if not API_KEY:
        raise RuntimeError("OPENAI_API_KEY secret is missing.")
    return OpenAI(api_key=API_KEY, timeout=1800, max_retries=3)

def parse_json(value):
    value = value.strip()
    value = re.sub(r"^```json\s*", "", value)
    value = re.sub(r"\s*```$", "", value)
    return json.loads(value)

def write_screenplay(data, folder):
    lines = [
        f"OPEN UNTIL DAWN — EPISODE {EPISODE}",
        data.get("title", ""),
        data.get("logline", ""),
        ""
    ]

    for scene in data.get("scenes", []):
        lines += [
            "",
            scene.get("location", ""),
            scene.get("visual", ""),
            scene.get("action", ""),
            "CAMERA: " + scene.get("camera", ""),
            "LIGHTING: " + scene.get("lighting", "")
        ]

        for dialogue in scene.get("dialogue", []):
            lines.append(
                f"{dialogue.get('character', '').upper()}: "
                f"{dialogue.get('line', '')}"
            )

        lines.append("SOUND: " + scene.get("sound", ""))

    lines += ["", "ENDING HOOK", data.get("ending_hook", "")]
    path = folder / "screenplay.txt"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path

def create_story(client, folder):
    prompt = f"""
You are the showrunner of an original cinematic animated drama.

Series bible:
{BIBLE}

Write episode {EPISODE}.

Return ONLY valid JSON:
{{
 "title": "episode title",
 "logline": "one sentence",
 "continuity_notes": ["..."],
 "scenes": [
  {{
   "location": "INT. MORROW'S DINER - NIGHT",
   "visual": "detailed visual description",
   "action": "physical action",
   "camera": "camera direction",
   "lighting": "lighting direction",
   "dialogue": [
    {{
     "character": "Lena Morrow",
     "line": "spoken dialogue",
     "emotion": "performance direction"
    }}
   ],
   "sound": "ambience and sound effects",
   "video_prompt": "detailed cinematic shot prompt"
  }}
 ],
 "ending_hook": "..."
}}

Write 6-8 substantial scenes.
Use complete conversations, not narration summaries.
Make characters emotionally complex and consistent.
Do not resolve the entire season in one episode.
Every scene must have a filmable visual action.
"""

    response = client.responses.create(
        model=TEXT_MODEL,
        instructions="Write original premium television screenplays. Return JSON only.",
        input=prompt,
        max_output_tokens=12000
    )

    data = parse_json(response.output_text)
    (folder / "episode.json").write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )
    write_screenplay(data, folder)
    return data

def create_image(client, scene, number, folder):
    prompt = f"""
Create a cinematic 3D animated film still.

Series visual continuity:
{BIBLE}

Scene:
{scene.get('visual')}

Action:
{scene.get('action')}

Location:
{scene.get('location')}

Lighting:
{scene.get('lighting')}

Camera:
{scene.get('camera')}

Wide cinematic composition, expressive natural faces,
consistent character appearances, detailed environment,
professional animated-film quality, no text or logos.
"""

    result = client.images.generate(
        model=IMAGE_MODEL,
        prompt=prompt,
        size="1536x1024",
        quality="medium",
        n=1
    )

    image_data = base64.b64decode(result.data[0].b64_json)
    path = folder / f"scene_{number:02d}.png"
    path.write_bytes(image_data)
    return path

def create_video(scene, number, folder):
    headers = {"Authorization": f"Bearer {API_KEY}"}

    prompt = f"""
Original cinematic 3D animated drama.

Series continuity:
{BIBLE}

Scene:
{scene.get('visual')}

Action:
{scene.get('action')}

Camera:
{scene.get('camera')}

Lighting:
{scene.get('lighting')}

Dialogue direction:
{scene.get('video_prompt')}

One continuous cinematic shot.
Natural body movement and subtle facial acting.
Consistent characters. No subtitles or text.
"""

    response = requests.post(
        "https://api.openai.com/v1/videos",
        headers=headers,
        data={
            "model": VIDEO_MODEL,
            "prompt": prompt,
            "size": "1280x720",
            "seconds": "8"
        },
        timeout=180
    )

    if not response.ok:
        raise RuntimeError("Video request failed: " + response.text[:1000])

    video_id = response.json()["id"]
    log(f"Video job created: {video_id}")

    deadline = time.time() + 3600

    while time.time() < deadline:
        time.sleep(15)

        result = requests.get(
            f"https://api.openai.com/v1/videos/{video_id}",
            headers=headers,
            timeout=90
        )
        result.raise_for_status()

        status = result.json()
        state = status.get("status")
        log(f"Shot {number}: {state}")

        if state == "completed":
            break

        if state in ("failed", "cancelled"):
            raise RuntimeError(str(status))
    else:
        raise TimeoutError("Video generation timed out.")

    download = requests.get(
        f"https://api.openai.com/v1/videos/{video_id}/content",
        headers=headers,
        timeout=600
    )
    download.raise_for_status()

    path = folder / f"shot_{number:02d}.mp4"
    path.write_bytes(download.content)
    return path

def create_dialogue_audio(client, data, folder):
    """
    Creates separate character dialogue recordings.
    These are archived separately; automatic lip-sync alignment
    is not yet implemented in this first version.
    """
    voice_map = {
        "Lena Morrow": "coral",
        "Daniel Reed": "onyx",
        "Maya Brooks": "shimmer",
        "Elias Morrow": "echo"
    }

    count = 0

    for scene in data.get("scenes", []):
        for line in scene.get("dialogue", []):
            text = line.get("line", "")
            if not text:
                continue

            character = line.get("character", "")
            voice = voice_map.get(character, "alloy")

            audio = client.audio.speech.create(
                model=TTS_MODEL,
                voice=voice,
                input=text,
                instructions=(
                    f"Character: {character}. "
                    f"Emotion: {line.get('emotion', 'natural')}. "
                    "Perform natural dramatic dialogue. "
                    "This is an AI-generated voice."
                )
            )

            count += 1
            path = folder / f"dialogue_{count:03d}.mp3"
            path.write_bytes(audio.read())

    log(f"Generated {count} dialogue recordings.")

def blender_title(folder, title):
    blender = shutil.which("blender")

    if not blender:
        log("Blender unavailable; skipping 3D title slate.")
        return None

    title = title.replace('"', "'")[:60]
    image = folder / "title.png"
    script = folder / "title_scene.py"

    script.write_text(f'''
import bpy
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE_NEXT"
scene.render.resolution_x = 1920
scene.render.resolution_y = 1080
scene.render.resolution_percentage = 60
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = r"{image.as_posix()}"

bpy.ops.object.text_add()
obj = bpy.context.object
obj.data.body = "ANIMORA ORIGINALS"
obj.data.align_x = "CENTER"
obj.data.extrude = 0.04
obj.location = (0, 0, 0)

mat = bpy.data.materials.new("Ivory")
mat.diffuse_color = (0.95, 0.82, 0.62, 1)
obj.data.materials.append(mat)

bpy.ops.object.text_add()
sub = bpy.context.object
sub.data.body = "{title}"
sub.data.align_x = "CENTER"
sub.data.size = 0.4
sub.location = (0, -0.8, 0)
sub.data.materials.append(mat)

bpy.ops.object.camera_add(location=(0, 0, 8))
camera = bpy.context.object
camera.data.type = "ORTHO"
camera.data.ortho_scale = 10
scene.camera = camera

bpy.ops.object.light_add(type="AREA", location=(0, 2, 5))
bpy.context.object.data.energy = 1500
scene.world.color = (0.008, 0.008, 0.02)

bpy.ops.render.render(write_still=True)
''', encoding="utf-8")

    command([blender, "-b", "--python", str(script)])

    if not image.exists():
        return None

    video = folder / "title.mp4"
    command([
        "ffmpeg", "-y", "-loop", "1", "-i", str(image),
        "-t", "3", "-vf", "scale=1920:1080,format=yuv420p",
        "-r", "24", "-c:v", "libx264", str(video)
    ])
    return video

def assemble(clips, title_clip, folder):
    if not clips:
        return None

    ordered = ([title_clip] if title_clip else []) + clips
    listing = folder / "concat.txt"

    listing.write_text(
        "".join(f"file '{p.resolve()}'\n" for p in ordered),
        encoding="utf-8"
    )

    output = folder / f"ANIMORA_EPISODE_{EPISODE}.mp4"

    command([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", str(listing),
        "-c:v", "libx264", "-preset", "veryfast",
        "-crf", "21", "-an", "-movflags", "+faststart",
        str(output)
    ])

    return output

def telegram_send(path):
    if not BOT_TOKEN or not CHANNEL_ID:
        log("Telegram credentials missing.")
        return

    if not path.exists() or path.stat().st_size > 49 * 1024 * 1024:
        log(f"Skipping missing or oversized Telegram file: {path.name}")
        return

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendDocument"

    with path.open("rb") as file:
        result = requests.post(
            url,
            data={
                "chat_id": CHANNEL_ID,
                "caption": f"ANIMORA production: {path.name}"
            },
            files={"document": (path.name, file)},
            timeout=300
        )

    if not result.ok:
        log("Telegram error: " + result.text[:500])
    else:
        log("Delivered to Telegram: " + path.name)

def main():
    log("ANIMORA Production Engine starting.")

    if not PAID_OK:
        log("COST LOCK ACTIVE. No OpenAI API calls made.")
        return

    ai = client()

    folder = OUT / f"episode_{EPISODE}"
    folder.mkdir(exist_ok=True)

    data = create_story(ai, folder)
    scenes = data.get("scenes", [])[:MAX_SHOTS]

    if MODE in ("images", "full"):
        for i, scene in enumerate(scenes, 1):
            create_image(ai, scene, i, folder)

    if MODE == "full":
        clips = []

        for i, scene in enumerate(scenes, 1):
            clips.append(create_video(scene, i, folder))

        create_dialogue_audio(ai, data, folder)

        title = blender_title(folder, data.get("title", "OPEN UNTIL DAWN"))
        final_video = assemble(clips, title, folder)

        if final_video:
            telegram_send(final_video)

    telegram_send(folder / "screenplay.txt")
    telegram_send(folder / "episode.json")

    log("Production workflow finished.")

if __name__ == "__main__":
    main()
