# YouTube Prediction - Transcript Processing Features

## 🎯 Overview

The YouTube Prediction application now includes advanced **transcript processing capabilities** that leverage Google Cloud services and AI models to analyze video content. This enables:

- ✅ **Automatic Transcription**: Extract speech from video audio
- ✅ **Multi-Language Support**: Detect and translate 15+ languages
- ✅ **Content Analysis**: Evaluate quality, sentiment, professionalism, and toxicity
- ✅ **AI Feedback**: Get intelligent insights from Google Gemini AI
- ✅ **Complete Pipeline**: Process everything in one request

---

## 🚀 Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Google Cloud

Run the setup helper:
```bash
python setup_google_cloud.py
```

Or manually set environment variables:

**Windows (Command Prompt):**
```cmd
set GOOGLE_APPLICATION_CREDENTIALS=C:\path\to\credentials.json
set GOOGLE_API_KEY=your_gemini_api_key
```

**Linux/Mac:**
```bash
export GOOGLE_APPLICATION_CREDENTIALS=/path/to/credentials.json
export GOOGLE_API_KEY=your_gemini_api_key
```

### 3. Start the Server

```bash
python manage.py runserver
```

---

## 📊 Key Features

### 1. Transcript Extraction
Automatically extract and transcribe audio from videos using OpenAI's Whisper model.

**Quality Levels:**
- Excellent: Clear audio, minimal background noise
- Good: Usable audio with minor quality issues
- Fair: Audio is understandable but has notable background noise
- Poor: Difficult to understand or very low quality

### 2. Language Detection
Identify the language of transcripts with confidence scoring.

**Supported Languages:** English, Spanish, French, German, Italian, Portuguese, Russian, Japanese, Korean, Chinese, Arabic, Hindi, Thai, Vietnamese, and more.

### 3. Automatic Translation
Convert non-English transcripts to English for unified analysis.

**Features:**
- Uses Google Cloud Translation API (primary)
- Falls back to TextBlob if Google unavailable
- Preserves original transcript
- Tracks translation confidence

### 4. Content Analysis
Comprehensive evaluation of transcript quality and characteristics.

**Metrics:**
| Metric | Range | What It Means |
|--------|-------|---------------|
| Quality Score | 0-100 | Overall transcript quality |
| Sentiment | Negative/Neutral/Positive | Tone and attitude |
| Toxicity Score | 0-100 | Inappropriate language level |
| Professionalism | 0-100 | Business/formal appropriateness |
| Clarity Score | 0-100 | Structure and readability |
| Lexical Diversity | 0-1 | Vocabulary variety |

### 5. AI-Powered Feedback
Get detailed insights and recommendations from Google Gemini AI.

**Feedback Includes:**
- Main topic identification
- Target audience assessment
- Content relevance evaluation
- Specific improvement suggestions
- Engagement level rating
- Call-to-action effectiveness

---

## 🔌 API Reference

### Complete Processing Pipeline
```
POST /api/transcript/process/
```
Runs: Extract → Detect → Translate → Analyze → Feedback

**Request:**
```bash
curl -X POST http://localhost:8000/api/transcript/process/ \
  -H "Authorization: Bearer TOKEN" \
  -F "video=@video.mp4"
```

**Response:**
```json
{
  "success": true,
  "transcript": "Video transcript text...",
  "language": "en",
  "translated": "English version if needed...",
  "analysis": {
    "quality_score": 82.5,
    "sentiment": "Positive",
    "toxicity_score": 5,
    "professionalism_score": 78.3,
    "clarity_score": 85.0,
    "word_count": 450,
    "key_topics": ["topic1", "topic2"]
  },
  "ai_feedback": {
    "source": "Google Gemini AI",
    "feedback": "Detailed feedback here...",
    "quality": "high"
  }
}
```

### Extract Transcript Only
```
POST /api/transcript/
```
Extract speech from video without additional processing.

### Detect Language
```
POST /api/transcript/detect-language/
```
Identify language from text.

**Request:**
```json
{
  "transcript": "Text to analyze..."
}
```

### Translate Transcript
```
POST /api/transcript/translate/
```
Translate to English (or specify target language).

**Request:**
```json
{
  "transcript": "Non-English text...",
  "source_language": "es"
}
```

### Analyze Content
```
POST /api/transcript/analyze/
```
Evaluate transcript quality and get AI feedback.

**Request:**
```json
{
  "transcript": "Text to analyze..."
}
```

---

## 💻 Code Examples

### Python

```python
import requests

# Initialize
BASE_URL = "http://localhost:8000"
HEADERS = {"Authorization": f"Bearer {token}"}

# Process video
with open("video.mp4", "rb") as f:
    response = requests.post(
        f"{BASE_URL}/api/transcript/process/",
        headers=HEADERS,
        files={"video": f}
    )
    
result = response.json()
print(f"Quality Score: {result['analysis']['quality_score']}")
print(f"Sentiment: {result['analysis']['sentiment']}")
print(f"AI Feedback: {result['ai_feedback']['feedback']}")

# Analyze text
response = requests.post(
    f"{BASE_URL}/api/transcript/analyze/",
    headers=HEADERS,
    json={"transcript": "Your text here..."}
)
analysis = response.json()
```

### JavaScript

```javascript
// Process video
const formData = new FormData();
formData.append('video', videoFile);

const response = await fetch('/api/transcript/process/', {
    method: 'POST',
    headers: {
        'Authorization': `Bearer ${token}`
    },
    body: formData
});

const result = await response.json();

// Display results
console.log(`Quality: ${result.analysis.quality_score}%`);
console.log(`Sentiment: ${result.analysis.sentiment}`);
console.log(`Feedback: ${result.ai_feedback.feedback}`);

// Analyze text
const textResponse = await fetch('/api/transcript/analyze/', {
    method: 'POST',
    headers: {
        'Authorization': `Bearer ${token}`,
        'Content-Type': 'application/json'
    },
    body: JSON.stringify({ transcript: "Your text..." })
});
```

---

## 📋 Content Quality Guidelines

### Excellent Content (85+)
- ✓ Professional tone and structure
- ✓ Clear, engaging language
- ✓ Rich vocabulary (diversity 0.6+)
- ✓ Appropriate sentiment
- ✓ No toxic language
- ✓ 15-20 words per sentence average

### Good Content (70-84)
- ✓ Good structure with minor issues
- ✓ Mostly clear language
- ✓ Reasonable vocabulary diversity
- ✓ Generally positive tone
- ✓ Minimal inappropriate content
- ✓ Sentence length variation

### Fair Content (60-69)
- ⚠ Basic structure present
- ⚠ Some clarity issues
- ⚠ Limited vocabulary range
- ⚠ Neutral/mixed sentiment
- ⚠ Minor tone inconsistencies
- ⚠ Needs enhancement

### Poor Content (Below 60)
- ✗ Weak structure
- ✗ Difficult to follow
- ✗ Very limited vocabulary
- ✗ Negative sentiment
- ✗ Potential toxic language
- ✗ Requires significant revision

---

## 🔧 Troubleshooting

### Issue: "Google Cloud libraries not available"
**Solution:**
```bash
pip install google-cloud-speech google-cloud-translate
```

### Issue: "GOOGLE_APPLICATION_CREDENTIALS environment variable not set"
**Solution:**
1. Download JSON key from Google Cloud Console
2. Set environment variable:
   - Windows: `set GOOGLE_APPLICATION_CREDENTIALS=path/to/key.json`
   - Linux/Mac: `export GOOGLE_APPLICATION_CREDENTIALS=path/to/key.json`

### Issue: "No audio detected in video"
**Solution:**
- Ensure video file contains audio track
- Use supported format (MP4, WebM, etc.)
- Check audio codec is supported

### Issue: Translation not working
**Solution:**
- Check `GOOGLE_API_KEY` is set (needed for fallback)
- Run: `python -m textblob.download_corpora`
- Verify internet connection

### Issue: Slow processing
**Solutions:**
- Use smaller Whisper model (edit views.py)
- Ensure GPU is enabled if available
- Process shorter videos first
- Check system resources

---

## 🔐 Security & Privacy

- **API Keys**: Never commit API keys to version control
- **Credentials**: Store JSON keys securely
- **Data**: Videos are temporary and deleted after processing
- **Encryption**: Use HTTPS in production
- **Rate Limiting**: Implement API rate limits
- **User Data**: Comply with data protection regulations

---

## 📈 Performance Tips

1. **Optimize Audio Quality**: Clear audio improves accuracy
2. **Use Appropriate Video Format**: MP4 with H.264 codec recommended
3. **Enable GPU**: Significantly speeds up processing
4. **Batch Processing**: Process multiple videos efficiently
5. **Caching**: Cache results to avoid re-processing
6. **Monitor APIs**: Track usage to manage costs

---

## 🛠️ Advanced Configuration

### Change Whisper Model Size
Edit `views.py`:
```python
# Default: 'small' (good balance)
# Options: 'tiny', 'small', 'base', 'medium', 'large'
whisper_model_size = 'small'

def get_whisper_model(model_size='small'):  # Change here
    ...
```

### Adjust Analysis Thresholds
Modify scoring parameters in analysis functions to suit your needs.

### Use Custom Language Models
Replace sentence transformer with your own model:
```python
custom_model = SentenceTransformer('your-model-name')
```

---

## 📚 Documentation

- [Full API Guide](./TRANSCRIPT_PROCESSING_GUIDE.md)
- [Google Cloud Speech-to-Text](https://cloud.google.com/speech-to-text/docs)
- [Google Cloud Translation](https://cloud.google.com/translate/docs)
- [Google Generative AI](https://ai.google.dev/)
- [OpenAI Whisper](https://github.com/openai/whisper)

---

## 📊 System Architecture

```
Video Input
    ↓
[Audio Extraction]
    ↓
[Whisper Transcription] → Raw Transcript
    ↓
[Language Detection] → Language Code
    ↓
[Google Translation] → English Version
    ↓
[Content Analysis]
├─ Quality Metrics
├─ Sentiment Analysis
├─ Toxicity Check
├─ Professionalism Score
└─ Clarity Evaluation
    ↓
[Google Gemini AI] → Detailed Feedback
    ↓
API Response with All Results
```

---

## 📝 Version History

**v1.0 (Current)**
- Complete transcript processing pipeline
- Multi-language support (15+ languages)
- Content quality analysis with multiple metrics
- Sentiment and toxicity detection
- Google Gemini AI feedback
- Fallback systems for all features
- Setup helper script
- Comprehensive documentation

---

## 🤝 Contributing

Improvements and contributions are welcome! Please:
1. Test changes thoroughly
2. Follow existing code style
3. Update documentation
4. Add error handling

---

## 📞 Support

For issues or questions:
1. Check [troubleshooting section](#-troubleshooting)
2. Review documentation files
3. Run setup verification: `python setup_google_cloud.py --verify`
4. Check logs for error details

---

## 📄 License

Same as main YouTube Prediction project.

---

**Last Updated:** January 19, 2026

**Status:** ✅ Production Ready
