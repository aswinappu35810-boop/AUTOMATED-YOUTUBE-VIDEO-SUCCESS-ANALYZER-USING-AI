```
╔═══════════════════════════════════════════════════════════════════════════╗
║          YOUTUBE PREDICTION - TRANSCRIPT PROCESSING ARCHITECTURE           ║
║                          Technical Overview                                ║
╚═══════════════════════════════════════════════════════════════════════════╝

┌─────────────────────────────────────────────────────────────────────────────┐
│                           PROCESSING PIPELINE                               │
└─────────────────────────────────────────────────────────────────────────────┘

USER REQUEST (Video File)
         │
         ▼
    ┌─────────────────────────────────────────────────────────────┐
    │ API ENDPOINT: /api/transcript/process/                      │
    │ - Authentication check (@login_required)                    │
    │ - File validation                                           │
    │ - Error handling wrapper                                    │
    └─────────────────────────────────────────────────────────────┘
         │
         ▼
    ┌─────────────────────────────────────────────────────────────┐
    │ STEP 1: AUDIO EXTRACTION & TRANSCRIPTION                   │
    │ Function: enhanced_analyze_audio()                          │
    │                                                             │
    │ Process:                                                    │
    │ 1. Extract audio from video using moviepy                  │
    │ 2. Convert to WAV format                                   │
    │ 3. Load audio using librosa                                │
    │ 4. Calculate audio quality metrics:                        │
    │    - RMS (loudness)                                        │
    │    - Spectral flatness (noise level)                       │
    │    - Overall clarity score                                 │
    │ 5. Transcribe using Whisper AI:                           │
    │    - Model size: small (optimized)                        │
    │    - Beam search: 5 beams for accuracy                    │
    │    - Max length: 2000 tokens                              │
    │                                                             │
    │ Output: {transcript, audio_quality, noise_level, ...}     │
    └─────────────────────────────────────────────────────────────┘
         │
         ▼
    ┌─────────────────────────────────────────────────────────────┐
    │ STEP 2: LANGUAGE DETECTION                                 │
    │ Function: detect_language(text)                            │
    │                                                             │
    │ Priority Chain:                                            │
    │ 1. ✓ Google Cloud Translation API (primary)               │
    │    └─ Returns: language code + confidence                 │
    │                                                             │
    │ 2. ✗ Fallback: TextBlob language detection               │
    │    └─ Returns: language code + 0.75 confidence           │
    │                                                             │
    │ 3. ✗ Final Fallback: Pattern matching                     │
    │    └─ Returns: language guess + 0.3 confidence           │
    │                                                             │
    │ Output: {language_code, confidence}                       │
    │ Example: {'language': 'es', 'confidence': 0.92}           │
    └─────────────────────────────────────────────────────────────┘
         │
         ▼
    ┌─────────────────────────────────────────────────────────────┐
    │ STEP 3: TRANSLATION TO ENGLISH                            │
    │ Function: translate_transcript_to_english()               │
    │                                                             │
    │ If language == 'en':                                       │
    │ └─ Return original transcript (no translation)             │
    │                                                             │
    │ Else:                                                      │
    │ 1. ✓ Google Cloud Translation API (primary)               │
    │    └─ translate_text(source_lang, target='en')            │
    │                                                             │
    │ 2. ✗ Fallback: TextBlob.translate()                       │
    │    └─ Lower accuracy, local processing                    │
    │                                                             │
    │ 3. ✗ Final Fallback: Return original                      │
    │    └─ If both fail, use original with warning             │
    │                                                             │
    │ Output: {translated_text, language, confidence}           │
    └─────────────────────────────────────────────────────────────┘
         │
         ▼
    ┌─────────────────────────────────────────────────────────────┐
    │ STEP 4: CONTENT ANALYSIS                                  │
    │ Function: analyze_transcript_content(transcript)          │
    │                                                             │
    │ Metrics Calculated:                                        │
    │                                                             │
    │ A) BASIC METRICS                                          │
    │    ├─ Word count                                          │
    │    ├─ Character count                                     │
    │    ├─ Sentence count                                      │
    │    ├─ Unique word count                                   │
    │    ├─ Lexical diversity (unique/total)                    │
    │    └─ Average word length                                 │
    │                                                             │
    │ B) QUALITY SCORE (0-100)                                  │
    │    ├─ Lexical diversity: 0.3<x<0.8 = 80pts              │
    │    ├─ Word length: 4<x<6 = 85pts                         │
    │    └─ Length adequacy: >100words = 85pts                 │
    │    └─ Average = Quality Score                             │
    │                                                             │
    │ C) SENTIMENT ANALYSIS (with RoBERTa)                      │
    │    ├─ Model: twitter-roberta-base-sentiment-latest       │
    │    ├─ Categories: Negative / Neutral / Positive          │
    │    └─ Confidence score: 0-100                            │
    │                                                             │
    │ D) TOXICITY CHECK (Pattern + ML)                          │
    │    ├─ Regex patterns for toxic words                      │
    │    ├─ Weight scoring: 0.8 / 0.3 / 0.6                    │
    │    └─ Final score: 0-100                                 │
    │                                                             │
    │ E) PROFESSIONALISM SCORE (0-100)                          │
    │    ├─ Grammar quality                                     │
    │    ├─ Tone analysis (sentiment-based)                     │
    │    ├─ Content appropriateness                             │
    │    └─ Sentence structure clarity                          │
    │                                                             │
    │ F) CLARITY SCORE (0-100)                                 │
    │    └─ Based on sentence length analysis                   │
    │                                                             │
    │ G) KEY TOPICS (Extraction)                                │
    │    ├─ Use sentence transformer (all-mpnet-base-v2)       │
    │    ├─ Embed sentences                                     │
    │    ├─ Find sentences closest to mean (most central)      │
    │    └─ Extract top 3-5 topics                              │
    │                                                             │
    │ H) FEEDBACK GENERATION                                    │
    │    ├─ Quality feedback                                    │
    │    ├─ Sentiment feedback                                  │
    │    ├─ Toxicity feedback                                   │
    │    ├─ Clarity feedback                                    │
    │    └─ Combined into list                                  │
    │                                                             │
    │ Output: {quality_score, sentiment, toxicity, ..., feedback}│
    └─────────────────────────────────────────────────────────────┘
         │
         ▼
    ┌─────────────────────────────────────────────────────────────┐
    │ STEP 5: AI-POWERED FEEDBACK                               │
    │ Function: generate_google_genai_feedback()                │
    │                                                             │
    │ Primary: Google Generative AI (Gemini Pro)                │
    │ ├─ Requires: GOOGLE_API_KEY environment variable         │
    │ ├─ Analyzes:                                              │
    │ │  - Main topic/theme                                    │
    │ │  - Target audience                                      │
    │ │  - Content relevance                                   │
    │ │  - Suggested improvements                             │
    │ │  - Engagement level (1-10)                            │
    │ │  - Call-to-action effectiveness                       │
    │ └─ Prompt: Detailed instruction + transcript (first 2000)│
    │                                                             │
    │ Fallback: Rule-based feedback generation                  │
    │ └─ If Gemini unavailable, use basic analysis             │
    │                                                             │
    │ Output: {source, feedback, quality}                       │
    └─────────────────────────────────────────────────────────────┘
         │
         ▼
    ┌─────────────────────────────────────────────────────────────┐
    │ RESPONSE COMPILATION                                      │
    │ Function: process_video_transcript_complete()             │
    │                                                             │
    │ Combines all outputs:                                      │
    │ {                                                          │
    │   "success": true,                                         │
    │   "transcript": "original text",                          │
    │   "language": "en",                                       │
    │   "language_confidence": 0.95,                            │
    │   "translated": "english version",                        │
    │   "translation_confidence": 0.88,                         │
    │   "audio_quality": "Good",                                │
    │   "analysis": {                                            │
    │     "quality_score": 82.5,                                │
    │     "word_count": 450,                                    │
    │     "sentiment": "Positive",                              │
    │     "sentiment_score": 82.3,                              │
    │     "toxicity_score": 5.2,                                │
    │     "professionalism_score": 75.8,                        │
    │     "clarity_score": 80.5,                                │
    │     "lexical_diversity": 0.65,                            │
    │     "key_topics": ["topic1", "topic2"],                  │
    │     "feedback": [...]                                     │
    │   },                                                       │
    │   "ai_feedback": {                                         │
    │     "source": "Google Gemini AI",                         │
    │     "feedback": "Detailed analysis...",                   │
    │     "quality": "high"                                     │
    │   }                                                        │
    │ }                                                          │
    └─────────────────────────────────────────────────────────────┘
         │
         ▼
  JSON Response (200 OK)
         │
         ▼
  USER receives complete analysis


┌─────────────────────────────────────────────────────────────────────────────┐
│                        ERROR HANDLING STRATEGY                              │
└─────────────────────────────────────────────────────────────────────────────┘

         API REQUEST
              │
              ▼
         ┌──────────┐
         │Validate  │─────(Error)────→ Return 400/401/403
         │Request   │
         └──────────┘
              │(OK)
              ▼
         ┌──────────┐
         │Try Step 1│─(Fail)─→ Return Error Message
         └──────────┘
              │(OK)
              ▼
         ┌──────────┐
         │Try Step 2│─┐
         │(Primary) │ │
         └──────────┘ │
              │(Fail) ▼
              │   ┌──────────┐
              │   │Try Step 2│─┐
              │   │(Fallback)│ │
              │   └──────────┘ │
              │        │(Fail) ▼
              │        │   ┌──────────┐
              │        │   │Try Step 2│
              │        │   │(Final)   │
              │        │   └──────────┘
              │        │
              └────────┴──→ Continue to next step
                      (At least one succeeded)

Exception Handling:
- Try/catch around each major step
- Graceful degradation
- Always return meaningful response
- Log errors server-side
- Generic messages to user


┌─────────────────────────────────────────────────────────────────────────────┐
│                        SERVICE DEPENDENCIES                                 │
└─────────────────────────────────────────────────────────────────────────────┘

EXTERNAL SERVICES:
├─ Google Cloud Speech-to-Text API
│  ├─ For: Audio transcription (fallback)
│  ├─ Requires: credentials.json + GOOGLE_APPLICATION_CREDENTIALS
│  └─ Status: Optional (uses Whisper as primary)
│
├─ Google Cloud Translation API
│  ├─ For: Language translation
│  ├─ Requires: credentials.json + GOOGLE_APPLICATION_CREDENTIALS
│  └─ Status: Primary (TextBlob as fallback)
│
└─ Google Generative AI (Gemini)
   ├─ For: AI feedback generation
   ├─ Requires: GOOGLE_API_KEY
   └─ Status: Optional (basic feedback as fallback)

LOCAL SERVICES:
├─ OpenAI Whisper (via Transformers)
│  ├─ For: Audio transcription (PRIMARY)
│  ├─ Model: openai/whisper-small
│  └─ GPU/CPU: Auto-detect
│
├─ Transformers (HuggingFace)
│  ├─ For: Sentiment analysis, embeddings
│  └─ Models: RoBERTa-base, All-MiniLM-L6
│
├─ Sentence Transformers
│  ├─ For: Topic extraction, semantic analysis
│  └─ Model: all-mpnet-base-v2
│
└─ MoviePy
   ├─ For: Video processing, audio extraction
   └─ Codec: PCM WAV


┌─────────────────────────────────────────────────────────────────────────────┐
│                          DATA FLOW DIAGRAM                                  │
└─────────────────────────────────────────────────────────────────────────────┘

                          EXTERNAL STORAGE
                                │
                 ┌──────────────┼──────────────┐
                 │              │              │
          Google Cloud    Google Gemini    Local Models
             APIs             API          (HuggingFace)
                 │              │              │
                 └──────────────┼──────────────┘
                                │
                        ┌───────▼───────┐
                        │  PROCESSING   │
                        │   ENGINE      │
                        └───┬───────┬───┘
                            │       │
                      ┌─────▼─┐  ┌──┴─────┐
                      │ CACHE │  │LOGGING │
                      └───────┘  └────────┘
                            │
                     ┌──────▼──────┐
                     │  DATABASE   │
                     │ VideoAnalysis│
                     └─────────────┘


┌─────────────────────────────────────────────────────────────────────────────┐
│                          FILE STRUCTURE                                     │
└─────────────────────────────────────────────────────────────────────────────┘

app/
├── views.py                      (Added ~900 lines)
│   ├── detect_language()
│   ├── translate_transcript_to_english()
│   ├── analyze_transcript_content()
│   ├── generate_google_genai_feedback()
│   ├── generate_basic_transcript_feedback()
│   ├── process_video_transcript_complete()
│   └── API endpoint functions (5 new)
│
├── urls.py                       (Updated with 5 routes)
│   ├── /api/transcript/
│   ├── /api/transcript/process/
│   ├── /api/transcript/detect-language/
│   ├── /api/transcript/translate/
│   └── /api/transcript/analyze/
│
└── (no model changes needed)

requirements.txt                  (Updated)
├── google-cloud-speech
├── google-cloud-translate
├── google-generativeai
└── textblob

setup_google_cloud.py             (New file - helper)

Documentation/
├── QUICKSTART.md                 (~150 lines)
├── TRANSCRIPT_README.md          (~400 lines)
├── TRANSCRIPT_PROCESSING_GUIDE.md (~400 lines)
├── IMPLEMENTATION_SUMMARY.md     (~350 lines)
└── README_NEW_FEATURES.md        (~300 lines)


┌─────────────────────────────────────────────────────────────────────────────┐
│                        PERFORMANCE METRICS                                  │
└─────────────────────────────────────────────────────────────────────────────┘

Task                          Time          Notes
────────────────────────────────────────────────────────────────────
Audio Extraction             5-30 sec      Depends on video length
Transcription (Whisper)      30-120 sec    1-2 min for long audio
Language Detection           <1 sec        Very fast
Translation (Google Cloud)   2-10 sec      Network dependent
Content Analysis             1-5 sec       Local ML processing
AI Feedback (Gemini)         5-15 sec      API response time
────────────────────────────────────────────────────────────────────
TOTAL (10-min video)         1-3 min       Combined time

Memory Usage:
- Whisper model (small):     1-2 GB
- Sentence transformer:      400-500 MB
- Processing buffer:         200-300 MB
- Total:                     ~2-3 GB

GPU:
- Significantly speeds up processing (2-3x faster)
- Auto-detects and uses if available
- Falls back to CPU gracefully


┌─────────────────────────────────────────────────────────────────────────────┐
│                        SCORING ALGORITHMS                                   │
└─────────────────────────────────────────────────────────────────────────────┘

QUALITY_SCORE = avg([diversity_score, complexity_score, length_score])
  where:
    diversity_score = 80 if 0.3 < lexical_diversity < 0.8 else ...
    complexity_score = 85 if 4 < avg_word_length < 6 else ...
    length_score = 85 if word_count > 100 else ...

PROFESSIONALISM = avg([grammar_score, tone_score, appropriateness_score, clarity_score])
  where:
    grammar_score = based on quality_score
    tone_score = 80 if sentiment=='Positive' else 85 if neutral else 65
    appropriateness_score = 85 if toxicity < 20 else 70 if < 40 else 40
    clarity_score = 85 if 8 < avg_sentence_length < 20 else ...

CLARITY = based on sentence length analysis
  where:
    8-20 words per sentence = 85 (optimal)
    5-8 or 20-30 = 75
    <5 = 60

TOXICITY = sum(weight * matches) for patterns
  where:
    "hate" group = 0.8 weight
    "insult" group = 0.6 weight
    "mild" group = 0.3 weight


┌─────────────────────────────────────────────────────────────────────────────┐
│                          SECURITY MEASURES                                  │
└─────────────────────────────────────────────────────────────────────────────┘

✓ Authentication: @login_required on all endpoints
✓ CSRF Protection: Proper Django CSRF handling
✓ Input Validation: File type and size checks
✓ Data Sanitization: Text content cleaned
✓ API Keys: Environment variables (never hardcoded)
✓ Temporary Files: Auto-deleted after processing
✓ Logging: Server-side detailed logs (no user data exposed)
✓ Error Messages: Generic to users, detailed in logs
✓ Rate Limiting: Can be added if needed
✓ HTTPS: Recommended in production


┌─────────────────────────────────────────────────────────────────────────────┐
│                        CONFIGURATION POINTS                                 │
└─────────────────────────────────────────────────────────────────────────────┘

Adjustable Parameters:
├─ Whisper model size: tiny, small, base, medium, large
├─ Translation service: Google Cloud vs TextBlob
├─ Sentiment model: Default or custom
├─ Quality thresholds: Scores for excellent/good/fair/poor
├─ Toxicity patterns: Add/remove/adjust patterns
├─ Language priorities: Reorder fallback chain
└─ API timeouts: Set appropriate limits

Environment Variables:
├─ GOOGLE_APPLICATION_CREDENTIALS: Path to JSON key
├─ GOOGLE_API_KEY: Gemini API key
└─ DEBUG: Set to False in production


┌─────────────────────────────────────────────────────────────────────────────┐
│                          MONITORING & LOGGING                               │
└─────────────────────────────────────────────────────────────────────────────┘

Logging Points:
├─ Model loading (success/failure)
├─ API calls (requests/responses)
├─ Processing steps (time taken)
├─ Errors (detailed messages)
├─ Fallback usage (service used)
└─ Performance metrics

Metrics to Track:
├─ API response times
├─ Success rate
├─ Error rate by type
├─ API usage (quota tracking)
├─ Model performance
└─ Resource utilization (CPU/GPU/Memory)

```

---

**Architecture Document Version**: 1.0
**Date**: January 19, 2026
**Status**: Production Ready ✅
