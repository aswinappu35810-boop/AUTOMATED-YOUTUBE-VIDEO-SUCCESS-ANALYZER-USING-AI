# Transcript Processing & Content Analysis Guide

## Overview

This guide covers the new transcript processing capabilities added to the YouTube Prediction application. The system can:

1. **Extract Audio**: Convert video to audio and transcribe using Whisper AI
2. **Detect Language**: Identify the language of the transcript (using Google Cloud or TextBlob)
3. **Translate to English**: Convert transcripts to English (using Google Cloud Translation or TextBlob)
4. **Analyze Content**: Evaluate quality, sentiment, professionalism, and toxicity
5. **Generate Feedback**: Provide AI-powered insights using Google Gemini AI

---

## Prerequisites

### 1. Install Required Packages

Update your environment by installing the required Google Cloud and AI libraries:

```bash
pip install -r requirements.txt
```

Key packages:
- `google-cloud-speech`: For speech-to-text transcription
- `google-cloud-translate`: For language detection and translation
- `google-generativeai`: For Gemini AI feedback generation
- `textblob`: Fallback for language detection/translation

### 2. Set Up Google Cloud Credentials

#### Option A: Using Google Cloud Services

1. **Create a Google Cloud Project**
   - Go to [Google Cloud Console](https://console.cloud.google.com/)
   - Create a new project
   - Enable the following APIs:
     - Cloud Speech-to-Text API
     - Cloud Translation API
     - Cloud Natural Language API

2. **Create Service Account**
   ```bash
   # Create a service account
   gcloud iam service-accounts create youtube-prediction --display-name "YouTube Prediction"
   
   # Grant necessary roles
   gcloud projects add-iam-policy-binding PROJECT_ID \
     --member=serviceAccount:youtube-prediction@PROJECT_ID.iam.gserviceaccount.com \
     --role=roles/speech.client
   
   gcloud projects add-iam-policy-binding PROJECT_ID \
     --member=serviceAccount:youtube-prediction@PROJECT_ID.iam.gserviceaccount.com \
     --role=roles/translate.admin
   ```

3. **Create and Download JSON Key**
   ```bash
   gcloud iam service-accounts keys create ~/youtube-prediction-key.json \
     --iam-account=youtube-prediction@PROJECT_ID.iam.gserviceaccount.com
   ```

4. **Set Environment Variable**
   ```bash
   # On Windows (Command Prompt)
   set GOOGLE_APPLICATION_CREDENTIALS=%USERPROFILE%\youtube-prediction-key.json
   
   # On Windows (PowerShell)
   $env:GOOGLE_APPLICATION_CREDENTIALS = "$env:USERPROFILE\youtube-prediction-key.json"
   
   # On Linux/Mac
   export GOOGLE_APPLICATION_CREDENTIALS=~/youtube-prediction-key.json
   ```

#### Option B: Using Gemini API (For Content Feedback)

1. Get your API key from [Google AI Studio](https://makersuite.google.com/app/apikey)
2. Set environment variable:
   ```bash
   # Windows (Command Prompt)
   set GOOGLE_API_KEY=your_api_key_here
   
   # Windows (PowerShell)
   $env:GOOGLE_API_KEY = "your_api_key_here"
   
   # Linux/Mac
   export GOOGLE_API_KEY=your_api_key_here
   ```

---

## API Endpoints

### 1. Complete Transcript Processing
**Endpoint:** `POST /api/transcript/process/`

Runs the entire pipeline: extract → detect language → translate → analyze → feedback

**Request:**
```bash
curl -X POST http://localhost:8000/api/transcript/process/ \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -F "video=@video.mp4"
```

**Response:**
```json
{
  "success": true,
  "transcript": "Hello everyone, welcome to my channel...",
  "language": "en",
  "language_confidence": 0.95,
  "translated": "Hello everyone, welcome to my channel...",
  "translation_confidence": 0.95,
  "audio_quality": "Good",
  "analysis": {
    "quality_score": 78.5,
    "word_count": 450,
    "sentiment": "Positive",
    "sentiment_score": 82.3,
    "toxicity_score": 5.2,
    "professionalism_score": 75.8,
    "clarity_score": 80.5,
    "lexical_diversity": 0.65,
    "key_topics": ["channel", "welcome", "video"],
    "feedback": [
      "✓ Excellent transcript quality",
      "✓ Positive sentiment detected - Engaging tone",
      "✓ Content is appropriate and non-toxic",
      "✓ Clear and well-structured"
    ]
  },
  "ai_feedback": {
    "source": "Google Gemini AI",
    "feedback": "Your transcript demonstrates...",
    "quality": "high"
  }
}
```

---

### 2. Extract Transcript
**Endpoint:** `POST /api/transcript/`

Extract transcript from video audio only

**Request:**
```bash
curl -X POST http://localhost:8000/api/transcript/ \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -F "video=@video.mp4"
```

**Response:**
```json
{
  "success": true,
  "transcript": "Extracted text from video audio..."
}
```

---

### 3. Detect Language
**Endpoint:** `POST /api/transcript/detect-language/`

Detect language from transcript text

**Request:**
```bash
curl -X POST http://localhost:8000/api/transcript/detect-language/ \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "transcript": "Bonjour tout le monde..."
  }'
```

**Response:**
```json
{
  "success": true,
  "language": "fr",
  "language_name": "French",
  "confidence": 0.92
}
```

---

### 4. Translate Transcript
**Endpoint:** `POST /api/transcript/translate/`

Translate transcript to English

**Request:**
```bash
curl -X POST http://localhost:8000/api/transcript/translate/ \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "transcript": "Hola, bienvenido a mi canal...",
    "source_language": "es"
  }'
```

**Response:**
```json
{
  "success": true,
  "original": "Hola, bienvenido a mi canal...",
  "translated": "Hello, welcome to my channel...",
  "source_language": "es",
  "final_language": "en",
  "confidence": 0.88,
  "translation_needed": false
}
```

---

### 5. Analyze Content
**Endpoint:** `POST /api/transcript/analyze/`

Analyze transcript quality and get AI feedback

**Request:**
```bash
curl -X POST http://localhost:8000/api/transcript/analyze/ \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "transcript": "Your transcript text here..."
  }'
```

**Response:**
```json
{
  "success": true,
  "analysis": {
    "quality_score": 75.2,
    "word_count": 325,
    "character_count": 2140,
    "sentence_count": 18,
    "sentiment": "Positive",
    "sentiment_score": 78.5,
    "toxicity_score": 8.3,
    "professionalism_score": 72.1,
    "clarity_score": 81.0,
    "lexical_diversity": 0.58,
    "avg_word_length": 4.8,
    "key_topics": ["content", "analysis", "quality"],
    "feedback": [
      "✓ Excellent transcript quality",
      "✓ Positive sentiment detected - Engaging tone",
      "✓ Content is appropriate and non-toxic"
    ]
  },
  "ai_feedback": {
    "source": "Google Gemini AI",
    "feedback": "Detailed analysis and suggestions...",
    "quality": "high"
  }
}
```

---

## Content Analysis Metrics Explained

### Quality Score (0-100)
- **85+**: Excellent - Professional, well-structured transcript
- **70-84**: Good - Solid content with minor improvements possible
- **60-69**: Fair - Acceptable but could be enhanced
- **Below 60**: Poor - Needs significant revision

### Sentiment Analysis
- **Positive**: Engaging, motivational, encouraging tone
- **Neutral**: Factual, informative, balanced
- **Negative**: Critical, pessimistic, discouraging tone

### Toxicity Score (0-100)
- **0-20**: Clean - No offensive language
- **20-40**: Minor Issues - Mild profanity or insults
- **40-60**: Moderate Issues - Inappropriate for family audiences
- **60+**: High Risk - Contains abusive or hateful content

### Professionalism Score (0-100)
- **80+**: Highly Professional - Suitable for corporate/business use
- **70-79**: Professional - Minor casual elements
- **60-69**: Semi-Professional - Mix of formal and casual
- **Below 60**: Casual - Informal tone

### Clarity Score (0-100)
- **80+**: Excellent clarity with well-structured sentences
- **70-79**: Good clarity, mostly understandable
- **60-69**: Adequate clarity with some unclear parts
- **Below 60**: Poor clarity, hard to follow

### Lexical Diversity (0-1)
- **0.7+**: Excellent vocabulary variety
- **0.5-0.7**: Good vocabulary range
- **0.3-0.5**: Limited vocabulary, repetitive
- **Below 0.3**: Very repetitive

---

## Language Support

The system supports 15+ languages including:

| Code | Language |
|------|----------|
| en | English |
| es | Spanish |
| fr | French |
| de | German |
| it | Italian |
| pt | Portuguese |
| ru | Russian |
| ja | Japanese |
| ko | Korean |
| zh | Chinese |
| ar | Arabic |
| hi | Hindi |
| th | Thai |
| vi | Vietnamese |

---

## Error Handling

### Common Errors

**No audio detected:**
```json
{
  "success": false,
  "error": "No audio detected in video"
}
```
*Solution: Ensure video has audio track*

**Translation unavailable:**
- System falls back to TextBlob if Google Cloud unavailable
- Returns original text if both fail

**API key not configured:**
```json
{
  "success": false,
  "error": "GOOGLE_API_KEY environment variable not set"
}
```
*Solution: Set environment variable with your Gemini API key*

---

## Usage Examples

### Python Example

```python
import requests
import json

# Set your authentication token
headers = {
    'Authorization': 'Bearer YOUR_TOKEN',
    'Content-Type': 'application/json'
}

# Example 1: Detect language
transcript = "Bonjour, comment allez-vous?"
response = requests.post(
    'http://localhost:8000/api/transcript/detect-language/',
    headers=headers,
    json={'transcript': transcript}
)
print(response.json())

# Example 2: Translate
response = requests.post(
    'http://localhost:8000/api/transcript/translate/',
    headers=headers,
    json={
        'transcript': 'Hola mundo',
        'source_language': 'es'
    }
)
print(response.json())

# Example 3: Complete processing
with open('video.mp4', 'rb') as f:
    files = {'video': f}
    response = requests.post(
        'http://localhost:8000/api/transcript/process/',
        headers={'Authorization': 'Bearer YOUR_TOKEN'},
        files=files
    )
print(response.json())
```

### JavaScript Example

```javascript
// Complete transcript processing
async function processVideo(videoFile) {
    const formData = new FormData();
    formData.append('video', videoFile);
    
    try {
        const response = await fetch('/api/transcript/process/', {
            method: 'POST',
            headers: {
                'Authorization': `Bearer ${token}`
            },
            body: formData
        });
        
        const data = await response.json();
        
        if (data.success) {
            console.log('Transcript:', data.transcript);
            console.log('Language:', data.language);
            console.log('Quality Score:', data.analysis.quality_score);
            console.log('Feedback:', data.ai_feedback.feedback);
        }
    } catch (error) {
        console.error('Error:', error);
    }
}

// Analyze content
async function analyzeContent(transcript) {
    try {
        const response = await fetch('/api/transcript/analyze/', {
            method: 'POST',
            headers: {
                'Authorization': `Bearer ${token}`,
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ transcript })
        });
        
        const data = await response.json();
        return data;
    } catch (error) {
        console.error('Error:', error);
    }
}
```

---

## Features Summary

| Feature | Description | API Endpoint |
|---------|-------------|--------------|
| **Extract Transcript** | Convert video audio to text | `/api/transcript/` |
| **Language Detection** | Identify transcript language | `/api/transcript/detect-language/` |
| **Auto Translation** | Translate to English | `/api/transcript/translate/` |
| **Content Analysis** | Evaluate quality, sentiment, professionalism | `/api/transcript/analyze/` |
| **AI Feedback** | Get insights from Google Gemini | `/api/transcript/process/` |
| **Complete Pipeline** | Run all steps in one request | `/api/transcript/process/` |

---

## Troubleshooting

### Issue: "Google Cloud libraries not available"
```bash
# Install missing packages
pip install google-cloud-speech google-cloud-translate
```

### Issue: Authentication errors
- Verify GOOGLE_APPLICATION_CREDENTIALS is set correctly
- Check service account has required permissions
- Ensure JSON key file is valid

### Issue: Translation not working
- Check GOOGLE_API_KEY is set for Gemini
- System automatically falls back to TextBlob
- TextBlob requires language data: `python -m textblob.download_corpora`

### Issue: Slow transcription
- Consider using smaller Whisper model (currently uses 'small')
- Videos with clear audio process faster
- Long videos may take several minutes

---

## Performance Tips

1. **Optimize Video Quality**: Clear audio improves transcription accuracy
2. **Batch Processing**: Process multiple videos if API limits allow
3. **Caching**: Results can be cached to avoid re-processing
4. **Model Size**: Adjust Whisper model size based on accuracy needs
5. **GPU**: Enable CUDA for faster processing if available

---

## Best Practices

✅ **DO:**
- Provide high-quality video with clear audio
- Use appropriate file formats (MP4, WebM)
- Monitor API usage for cost management
- Cache results when possible
- Handle errors gracefully

❌ **DON'T:**
- Process extremely long videos without timeouts
- Store sensitive API keys in code
- Make assumptions about language accuracy
- Ignore error responses
- Max out API quotas in production

---

## Support & Documentation

- [Google Cloud Speech-to-Text](https://cloud.google.com/speech-to-text/docs)
- [Google Cloud Translation](https://cloud.google.com/translate/docs)
- [Google Generative AI](https://ai.google.dev/)
- [Whisper Documentation](https://github.com/openai/whisper)
- [TextBlob Documentation](https://textblob.readthedocs.io/)

---

## Version History

**v1.0 (Current)**
- Complete transcript processing pipeline
- Multi-language support (15+ languages)
- Content quality analysis
- Sentiment & toxicity detection
- Google Gemini AI feedback
- Fallback systems for all features
