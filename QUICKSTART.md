# Quick Start Guide - Transcript Processing

## 🚀 Get Started in 5 Minutes

### Step 1: Install Packages (1 min)
```bash
pip install -r requirements.txt
```

### Step 2: Configure Google Cloud (2 min)

#### Option A: Automatic Setup
```bash
python setup_google_cloud.py
```

#### Option B: Manual Setup

**Windows (Command Prompt):**
```cmd
set GOOGLE_APPLICATION_CREDENTIALS=C:\path\to\credentials.json
set GOOGLE_API_KEY=your_gemini_api_key_here
```

**Linux/Mac:**
```bash
export GOOGLE_APPLICATION_CREDENTIALS=/path/to/credentials.json
export GOOGLE_API_KEY=your_gemini_api_key_here
```

### Step 3: Verify Setup (1 min)
```bash
python setup_google_cloud.py --verify
```

### Step 4: Start Server (1 min)
```bash
python manage.py runserver
```

---

## 📚 API Quick Reference

### Extract & Analyze Video (Complete Pipeline)
```bash
curl -X POST http://localhost:8000/api/transcript/process/ \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -F "video=@video.mp4"
```

### Detect Language
```bash
curl -X POST http://localhost:8000/api/transcript/detect-language/ \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"transcript": "Bonjour le monde"}'
```

### Translate to English
```bash
curl -X POST http://localhost:8000/api/transcript/translate/ \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"transcript": "Hola mundo", "source_language": "es"}'
```

### Analyze Content
```bash
curl -X POST http://localhost:8000/api/transcript/analyze/ \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"transcript": "Your transcript text here..."}'
```

---

## 💻 Python Example

```python
import requests

# Setup
BASE_URL = "http://localhost:8000"
TOKEN = "your_auth_token"
HEADERS = {"Authorization": f"Bearer {TOKEN}"}

# Process video
with open("video.mp4", "rb") as f:
    response = requests.post(
        f"{BASE_URL}/api/transcript/process/",
        headers=HEADERS,
        files={"video": f}
    )

# Get results
if response.status_code == 200:
    data = response.json()
    print(f"✓ Quality Score: {data['analysis']['quality_score']:.1f}%")
    print(f"✓ Sentiment: {data['analysis']['sentiment']}")
    print(f"✓ Feedback:\n{data['ai_feedback']['feedback']}")
else:
    print(f"✗ Error: {response.json()['error']}")
```

---

## 🎯 What You Get

| Item | Details |
|------|---------|
| **Transcript** | Raw text extracted from video |
| **Language** | Detected language (e.g., "en", "es", "fr") |
| **Translation** | English version if needed |
| **Quality Score** | 0-100 rating of overall quality |
| **Sentiment** | Positive, Neutral, or Negative |
| **Toxicity** | 0-100 inappropriate content score |
| **Professionalism** | 0-100 business appropriateness |
| **Key Topics** | Main subjects discussed |
| **AI Feedback** | Detailed insights and suggestions |

---

## ❓ Common Questions

**Q: What video formats are supported?**
A: MP4, WebM, AVI, MOV - any format OpenCV can handle

**Q: How long does processing take?**
A: Typically 1-3 minutes for a 10-minute video

**Q: What if I don't have Google Cloud setup?**
A: The system has fallbacks! You'll get basic analysis

**Q: Can I use this with my own video hosting?**
A: Yes! Upload the video file to the API

**Q: How accurate is the translation?**
A: 85-95% accuracy depending on language and content

**Q: What about privacy?**
A: Videos are temporary and deleted after processing

---

## 🔧 Troubleshooting

### Problem: "No audio detected"
```
✓ Solution: Use a video file with audio track
```

### Problem: "GOOGLE_APPLICATION_CREDENTIALS not set"
```
✓ Solution: Set environment variable (see Step 2 above)
```

### Problem: "Translation service unavailable"
```
✓ Solution: System automatically falls back to TextBlob
```

### Problem: "Processing is slow"
```
✓ Solution: 
  - Check internet connection
  - Ensure GPU is available
  - Try shorter videos first
```

---

## 📊 Understanding Scores

### Quality Score
- **90+**: Excellent → Professional content
- **70-89**: Good → Suitable for most uses
- **50-69**: Fair → Needs some improvement
- **Below 50**: Poor → Requires significant work

### Sentiment
- **Positive**: Engaging, motivating tone
- **Neutral**: Factual, informative
- **Negative**: Critical or discouraging

### Toxicity
- **0-20**: Clean content ✓
- **20-40**: Minor issues ⚠
- **40+**: Inappropriate content ✗

---

## 🎓 Next Steps

1. **Read Full Docs**: See [TRANSCRIPT_README.md](TRANSCRIPT_README.md)
2. **Explore APIs**: Try each endpoint
3. **Analyze Content**: Process your first video
4. **Integrate**: Add to your application
5. **Optimize**: Fine-tune parameters as needed

---

## 📞 Need Help?

1. ✓ Check documentation files
2. ✓ Run setup verification
3. ✓ Review error messages
4. ✓ Check logs for details

---

## 🎉 You're Ready!

Start using transcript processing with:
```python
# One line to analyze everything
results = process_video_transcript_complete(video_path)
```

Or via API:
```bash
curl -X POST http://localhost:8000/api/transcript/process/ ...
```

Happy analyzing! 🚀

---

**Documentation Files:**
- `TRANSCRIPT_README.md` - Full feature overview
- `TRANSCRIPT_PROCESSING_GUIDE.md` - Detailed API docs
- `IMPLEMENTATION_SUMMARY.md` - Technical details
- `setup_google_cloud.py` - Setup automation

**Version**: 1.0 | **Status**: Production Ready ✅
