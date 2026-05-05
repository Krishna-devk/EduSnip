import os
import sys
import io
import json
import subprocess
import hashlib
import imageio_ffmpeg
from dotenv import load_dotenv
from groq import Groq

load_dotenv()
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

# -------------------------
# Utils
# -------------------------

def generate_job_id(video_path: str) -> str:
    return hashlib.md5(video_path.encode()).hexdigest()[:8]

def to_seconds(hms: str) -> int:
    # Handle HH:MM:SS or HH:MM:SS,mmm or HH:MM:SS.mmm
    parts = hms.replace(",", ".").split(":")
    h = int(parts[0])
    m = int(parts[1])
    s = float(parts[2])  # Use float to handle milliseconds
    return int(h * 3600 + m * 60 + s)

def ensure_dir(p):
    os.makedirs(p, exist_ok=True)

def format_timestamp(seconds: float) -> str:
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds % 1) * 1000)
    return f"{hours:02}:{minutes:02}:{secs:02},{millis:03}"

def extract_transcript_segment(srt_text, start_hms, end_hms):
    """Extracts text segments between start and end times from SRT."""
    start_sec = to_seconds(start_hms)
    end_sec = to_seconds(end_hms)
    
    lines = srt_text.strip().split('\n')
    segment_text = []
    
    current_text = ""
    is_in_range = False
    
    for i in range(0, len(lines)):
        line = lines[i].strip()
        if " --> " in line:
            # Timestamp line: 00:00:01,000 --> 00:00:04,000
            s_str, e_str = line.split(" --> ")
            s_time = to_seconds(s_str)
            if s_time >= start_sec and s_time <= end_sec:
                is_in_range = True
            else:
                is_in_range = False
        elif line.isdigit() or line == "":
            continue
        else:
            # Text line
            if is_in_range:
                segment_text.append(line)
                
    return " ".join(segment_text)

# -------------------------
# Step 1: Extract audio (compressed)
# -------------------------

def extract_audio(video, audio_path):
    print("[Audio] Extracting audio (compressed)...")
    ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [
        ffmpeg_path, "-i", video,
        "-vn",
        "-ac", "1",          # mono
        "-ar", "16000",      # 16kHz
        "-b:a", "32k",       # 32 kbps (keeps long audio under limits more often)
        audio_path,
        "-y"
    ]
    subprocess.run(cmd, check=True)
    return audio_path

# -------------------------
# Step 2: Transcribe (Groq Whisper)
# -------------------------

def transcribe_groq(audio_path):
    print("[Transcribe] Transcribing via Groq (whisper-large-v3-turbo)...")
    with open(audio_path, "rb") as f:
        response = client.audio.transcriptions.create(
            file=f,
            model="whisper-large-v3-turbo",
            response_format="verbose_json"
        )
    
    # Convert verbose_json to SRT
    srt_lines = []
    for i, segment in enumerate(response.segments, start=1):
        start = format_timestamp(segment['start'])
        end = format_timestamp(segment['end'])
        text = segment['text'].strip()
        srt_lines.append(f"{i}")
        srt_lines.append(f"{start} --> {end}")
        srt_lines.append(f"{text}\n")
    
    return "\n".join(srt_lines)

# -------------------------
# Step 3: LLM Clip Detection (Groq Llama)
# -------------------------

SYSTEM_PROMPT = """You are a world-class Viral Content Strategist and Educational Video Editor. 
Your goal is to transform long-form educational content into high-impact, shareable short-form clips (Reels, TikToks, Shorts).

Return STRICT JSON only. No explanations, no markdown, no backticks.

Schema:
{
  "clips":[
    {
      "start_time": "HH:MM:SS",
      "end_time": "HH:MM:SS",
      "title": "Catchy, click-worthy title (max 10 words)",
      "description": "Brief summary of the value delivered (1-2 lines)"
    }
  ]
}

Selection Strategy (The "Viral Hook" Method):
1. THE HOOK: The clip MUST start with a strong hook—a question, a bold claim, or an intriguing statement within the first 3 seconds. Avoid slow intros.
2. NUGGET OF VALUE: Each clip must teach ONE specific concept or solve ONE specific problem perfectly.
3. STANDALONE QUALITY: If someone sees this clip without context, they should understand the core message.
4. RETENTION: End the clip at a logical "resolution" point or a compelling "loop" point. Avoid cutting off mid-word.

Rules:
- Pick exactly 2-3 of the most high-impact clips.
- Each clip should be 30–60 seconds long.
- Use the language of the video for the title (e.g., if the video is Hinglish, the title can be Hinglish).
- Ensure start_time and end_time align exactly with the transcript segments provided.
"""

def get_clips_llama(srt_text: str):
    print("[AI] Selecting clips via Llama 3.1 8B (Groq)...")

    resp = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Transcript:\n{srt_text}"}
        ],
        temperature=0.2,
        max_tokens=800,
    )

    text = resp.choices[0].message.content.strip()

    # Robust JSON extraction
    try:
        start = text.index("{")
        end = text.rindex("}") + 1
        data = json.loads(text[start:end])
        return data["clips"]
    except Exception:
        # Fallback: minimal safe default (first minute)
        print("[Warning] LLM JSON parse failed, using fallback clip")
        return [{
            "start_time": "00:00:10",
            "end_time": "00:00:50",
            "title": "Key Concept",
            "description": "Auto fallback segment"
        }]

# -------------------------
# Step 4: Metadata Enhancement (Phase 2 & 3)
# -------------------------

def enhance_metadata(title, clip_text):
    print(f"[AI] Enhancing metadata for: {title[:30]}...")
    
    # 1. Improve Title
    title_resp = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[
            {"role": "system", "content": "You are creating viral educational content. Rewrite the title to be catchy, curiosity-driven, student-friendly, and max 8 words. Return ONLY the rewritten title, no other text or options."},
            {"role": "user", "content": f"Original Title: {title}"}
        ]
    )
    new_title = title_resp.choices[0].message.content.strip().replace('"', '')

    # 2. YouTube Description
    desc_resp = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[
            {"role": "system", "content": "Write a YouTube Shorts description for this educational clip. Include a simple explanation, student-friendly tone, and 2-3 hashtags. Return ONLY the description text."},
            {"role": "user", "content": f"Clip Content: {clip_text}"}
        ]
    )
    description = desc_resp.choices[0].message.content.strip()

    # 3. Thumbnail Hook
    thumb_resp = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[
            {"role": "system", "content": "Generate a thumbnail text for a short educational video. Rules: Max 5 words, highly curiosity-driven, easy to read, no punctuation clutter. Return ONLY the text, no quotes or options."},
            {"role": "user", "content": f"Topic: {new_title}"}
        ]
    )
    thumbnail_hook = thumb_resp.choices[0].message.content.strip().replace('"', '')

    return {
        "viral_title": new_title,
        "youtube_description": description,
        "thumbnail_hook": thumbnail_hook
    }

def generate_slide_ideas(clip_text):
    print(f"[AI] Generating NCERT slide ideas...")
    resp = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[
            {"role": "system", "content": """Explain this content in simple visual terms for an educational slide. 
Return STRICT JSON only:
{
  "slides": [
    {
      "visual_idea": "What to show (images/diagrams)",
      "labels": ["label1", "label2"],
      "caption": "Short summary text for the slide"
    }
  ]
}"""},
            {"role": "user", "content": f"Text: {clip_text}"}
        ]
    )
    
    try:
        text = resp.choices[0].message.content.strip()
        start = text.index("{")
        end = text.rindex("}") + 1
        return json.loads(text[start:end])["slides"]
    except:
        return []

def score_clip(clip_text):
    print(f"[AI] Scoring clip quality...")
    resp = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[
            {"role": "system", "content": """Evaluate the following clip and assign scores (1-10) for Hook Strength, Clarity, and Engagement.
Return STRICT JSON only:
{
  "hook_score": 0,
  "clarity_score": 0,
  "engagement_score": 0,
  "total_score": 0
}"""},
            {"role": "user", "content": f"Clip: {clip_text}"}
        ]
    )
    try:
        text = resp.choices[0].message.content.strip()
        start = text.index("{")
        end = text.rindex("}") + 1
        return json.loads(text[start:end])
    except:
        return {"hook_score": 0, "clarity_score": 0, "engagement_score": 0, "total_score": 0}

# -------------------------
# Step 5: Render clips
# -------------------------

def render_clip(video, clip, index, out_dir):
    print(f"[Render] Rendering clip {index}: {clip.get('title','')}")
    start = to_seconds(clip["start_time"])
    end = to_seconds(clip["end_time"])
    duration = max(0, end - start)

    if duration <= 0 or duration > 90:
        print("[Warning] Invalid duration, skipping")
        return

    out16 = os.path.join(out_dir, f"clip_{index}_16x9.mp4")
    out9  = os.path.join(out_dir, f"clip_{index}_9x16.mp4")

    ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()
    # Fast cut (copy streams where possible)
    subprocess.run([
        ffmpeg_path, "-ss", str(start), "-i", video,
        "-t", str(duration),
        "-c", "copy",
        out16,
        "-y"
    ], check=True)

    # Vertical crop (re-encode due to filter)
    subprocess.run([
        ffmpeg_path, "-i", out16,
        "-vf", "crop=ih*9/16:ih",
        out9,
        "-y"
    ], check=True)

# -------------------------
# Step 5: Pipeline (idempotent)
# -------------------------

def run_pipeline(video_path: str):
    job_id = generate_job_id(video_path)
    out_dir = os.path.join("outputs", job_id)
    ensure_dir(out_dir)

    srt_path   = os.path.join(out_dir, "transcript.srt")
    clips_path = os.path.join(out_dir, "clips.json")
    audio_path = os.path.join(out_dir, "audio.mp3")

    print(f"[Job] Job ID: {job_id}")

    # ---- Transcript (idempotent) ----
    if os.path.exists(srt_path):
        print("🔁 Using cached transcript")
        with open(srt_path, "r", encoding="utf-8") as f:
            srt = f.read()
    else:
        audio = extract_audio(video_path, audio_path)
        srt = transcribe_groq(audio)
        with open(srt_path, "w", encoding="utf-8") as f:
            f.write(srt)

    # ---- Clips (idempotent) ----
    if os.path.exists(clips_path):
        print("🔁 Using cached clips")
        with open(clips_path, "r", encoding="utf-8") as f:
            clips = json.load(f)
    else:
        clips = get_clips_llama(srt)
        with open(clips_path, "w", encoding="utf-8") as f:
            json.dump(clips, f, indent=2)

    print(f"[Info] Clips found: {len(clips)}")

    # ---- Render & Enhance ----
    for i, clip in enumerate(clips, start=1):
        # 1. Render Video
        render_clip(video_path, clip, i, out_dir)
        
        # 2. Enhance Metadata (Phase 2 & 3)
        segment_text = extract_transcript_segment(srt, clip["start_time"], clip["end_time"])
        enhanced = enhance_metadata(clip["title"], segment_text)
        
        # 3. Slide Ideas (Phase 5)
        slides = generate_slide_ideas(segment_text)

        # 4. Scoring (Phase 4)
        scores = score_clip(segment_text)
        
        # 5. Save detailed metadata
        clip_meta = {
            "index": i,
            "original_data": clip,
            "transcript_segment": segment_text,
            "enhanced": enhanced,
            "slide_ideas": slides,
            "scores": scores
        }
        meta_path = os.path.join(out_dir, f"clip_{i}_metadata.json")
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(clip_meta, f, indent=2, ensure_ascii=False)
        
        print(f"[Done] Clip {i} processed with viral metadata.")

    # ---- Payload (for future Remotion) ----
    payload = {
        "template": "VerticalReelV1",
        "dynamic_subtitles": True,
        "clips": clips
    }
    with open(os.path.join(out_dir, "remotion_payload.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    print(f"[Done] Done. Outputs in: {out_dir}")
    return job_id

# -------------------------
# Run directly
# -------------------------

if __name__ == "__main__":
    run_pipeline("sample.mp4")  # put your sample video here