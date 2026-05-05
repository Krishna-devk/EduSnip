# 🎓 EduSnip AI: Viral Educational Content Engine

EduSnip AI is a state-of-the-art video processing pipeline that transforms long educational lectures into high-impact, social-media-ready short-form content (Shorts, Reels, TikToks).

## 🚀 Key Features

- **⚡ Lightning-Fast Transcription**: Uses Groq Whisper-large-v3-turbo for near-instant speech-to-text.
- **🧠 AI Clip Strategy**: Automatically identifies the most engaging "hooks" and "value nuggets" from hours of footage.
- **🎬 Auto-Vertical Editing**: Automatically crops and renders landscape videos into 9:16 vertical format.
- **📈 Viral Metadata**: Generates curiosity-driven titles, YouTube descriptions, and thumbnail hooks.
- **📊 Quality Scoring**: AI-driven evaluation of each clip's hook strength and clarity.
- **📚 Visual Slide Planner**: Converts lecture segments into visual slide ideas for NCERT-style learning.

## 🛠️ Technology Stack

- **Python**: Core logic and pipeline orchestration.
- **Groq API**: High-performance AI for transcription (Whisper) and analysis (Llama 3.1).
- **FFmpeg**: Professional-grade video processing and vertical cropping.
- **FastAPI**: Backend API for processing video uploads.

## 📁 Project Structure

```text
work/
├── main.py            # FastAPI server for video uploads
├── pipeline.py        # Core AI & Editing pipeline
├── outputs/           # Generated clips and metadata
│   └── [job_id]/
│       ├── clip_1_9x16.mp4     # Vertical video
│       ├── clip_1_metadata.json # AI-generated titles, descriptions, and scores
│       └── transcript.srt       # Full lecture transcript
└── .env               # API Configuration
```

## 🎯 How to Run

1. **Install Dependencies**:
   ```bash
   uv sync
   ```

2. **Run the Pipeline Directly**:
   ```bash
   uv run python pipeline.py
   ```

3. **Start the API Server**:
   ```bash
   fastapi dev main.py
   ```

---

## 🎭 Demo Script (Phase-by-Phase)

> *"I built EduSnip AI to solve the problem of educational reach. It takes a 1-hour physics lecture and instantly produces 3 high-impact shorts. Here's how it works:"*

1. **Phase 1 (The Hook)**: *"The system scans the transcript to find the exact second the teacher asks a question or drops a major concept."*
2. **Phase 2 (The Polish)**: *"It then rewrites titles to be curiosity-driven—like changing 'Gravity Explained' to 'The Hidden Force Pulling You Down'."*
3. **Phase 3 (The Thumbnail)**: *"It suggests a 5-word hook for the thumbnail to maximize click-through rate."*
4. **Phase 4 (The Score)**: *"Every clip is assigned a 'Hook Score' to ensure only the best content gets posted."*
5. **Phase 5 (The Visuals)**: *"Finally, it suggests specific NCERT-style diagrams for the video, making it a complete educational package."*

---
*Created by [Your Name] for the Intent-Work Assignment.*
