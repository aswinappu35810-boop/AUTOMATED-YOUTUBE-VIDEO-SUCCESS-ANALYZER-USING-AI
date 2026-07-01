from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
from .models import Profile, VideoAnalysis
import json
import os
import cv2
import numpy as np
from datetime import datetime
import re
import torch
import torch.nn.functional as F
from PIL import Image
import librosa

# HuggingFace and AI imports
try:
    from transformers import CLIPProcessor, CLIPModel
    CLIP_AVAILABLE = True
except ImportError:
    CLIP_AVAILABLE = False
    print("Warning: transformers/torch not installed. Using fallback analysis.")

try:
    from transformers import BlipProcessor, BlipForConditionalGeneration  # Updated to standard BLIP
    BLIP_AVAILABLE = True
except ImportError:
    BLIP_AVAILABLE = False
    print("Warning: BLIP not available. Will use CLIP or fallback.")

# Ensure ffmpeg binary is discoverable (imageio-ffmpeg bundles it)
try:
    import imageio_ffmpeg
    _ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()
    os.environ["IMAGEIO_FFMPEG_EXE"] = _ffmpeg_path
    # Also make it available to pydub/moviepy/subprocess by adding to PATH
    _ffmpeg_dir = os.path.dirname(_ffmpeg_path)
    if _ffmpeg_dir not in os.environ.get("PATH", ""):
        os.environ["PATH"] = _ffmpeg_dir + os.pathsep + os.environ.get("PATH", "")
    print(f"ffmpeg binary found: {_ffmpeg_path}")
except Exception as _e:
    print(f"imageio-ffmpeg not available: {_e}")

try:
    from moviepy import VideoFileClip
    MOVIEPY_AVAILABLE = True
except ImportError:
    MOVIEPY_AVAILABLE = False
    print("Warning: moviepy not installed. Skipping audio analysis.")

# Primary: openai-whisper (pip install openai-whisper) — works without torchaudio
try:
    import whisper as openai_whisper
    OPENAI_WHISPER_AVAILABLE = True
    print("openai-whisper library available")
except ImportError:
    OPENAI_WHISPER_AVAILABLE = False
    print("Warning: openai-whisper not installed.")

# Fallback: SpeechRecognition (Google Web Speech API)
try:
    import speech_recognition as sr_lib
    SPEECH_RECOGNITION_AVAILABLE = True
    print("SpeechRecognition library available")
except ImportError:
    SPEECH_RECOGNITION_AVAILABLE = False
    print("Warning: SpeechRecognition not available.")

# Legacy: transformers Whisper (needs torchaudio)
try:
    from transformers import WhisperProcessor, WhisperForConditionalGeneration
    import torchaudio
    WHISPER_TRANSFORMERS_AVAILABLE = True
except (ImportError, OSError):
    WHISPER_TRANSFORMERS_AVAILABLE = False
    print("Warning: transformers Whisper (torchaudio) not available. Using openai-whisper or SpeechRecognition instead.")

try:
    from sentence_transformers import SentenceTransformer
    SENTENCE_TRANSFORMER_AVAILABLE = True
except ImportError:
    SENTENCE_TRANSFORMER_AVAILABLE = False
    print("Warning: sentence-transformers not available. Using basic NLP.")

try:
    from youtube_transcript_api import YouTubeTranscriptApi
    YOUTUBE_TRANSCRIPT_AVAILABLE = True
except ImportError:
    YOUTUBE_TRANSCRIPT_AVAILABLE = False
    print("Warning: youtube-transcript-api not available.")

try:
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    ENHANCED_MODELS_AVAILABLE = True
except ImportError:
    ENHANCED_MODELS_AVAILABLE = False
    print("Warning: Enhanced models not available. Using basic analysis.")

# GLOBAL MODEL INITIALIZATION (Lazy Loading)
_clip_model = None
_clip_processor = None
_blip_model = None
_blip_processor = None
_whisper_model = None
_whisper_processor = None
_sentence_model = None
_device = None
_enhanced_hook_model = None
_enhanced_hook_tokenizer = None
_enhanced_relevance_model = None
_enhanced_relevance_tokenizer = None
_zero_shot_classifier = None

def get_device():
    global _device
    if _device is None:
        _device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        print(f"Using device: {_device}")
    return _device

def get_clip_model():
    global _clip_model, _clip_processor
    if CLIP_AVAILABLE and _clip_model is None:
        try:
            print("Loading improved CLIP model...")
            model_name = "openai/clip-vit-large-patch14"  # Upgraded to larger model for better accuracy
            _clip_model = CLIPModel.from_pretrained(model_name).to(get_device())
            _clip_processor = CLIPProcessor.from_pretrained(model_name)
            _clip_model.eval()
            print("Improved CLIP model loaded successfully")
        except Exception as e:
            print(f"Failed to load CLIP model: {e}. Falling back to base model.")
            model_name = "openai/clip-vit-base-patch32"
            _clip_model = CLIPModel.from_pretrained(model_name).to(get_device())
            _clip_processor = CLIPProcessor.from_pretrained(model_name)
            _clip_model.eval()
    return _clip_model, _clip_processor

def get_blip_model():
    global _blip_model, _blip_processor
    if BLIP_AVAILABLE and _blip_model is None:
        try:
            print("Loading BLIP model...")
            model_name = "Salesforce/blip-image-captioning-large"  # Upgraded to larger BLIP for better captioning accuracy
            _blip_model = BlipForConditionalGeneration.from_pretrained(model_name, torch_dtype=torch.float16).to(get_device())
            _blip_processor = BlipProcessor.from_pretrained(model_name)
            _blip_model.eval()
            print("BLIP model loaded successfully")
        except Exception as e:
            print(f"Failed to load BLIP model: {e}")
            _blip_model = None
            _blip_processor = None
    return _blip_model, _blip_processor

_openai_whisper_model = None

def get_openai_whisper_model(model_size='base'):
    """Load openai-whisper model (doesn't need torchaudio)"""
    global _openai_whisper_model
    if OPENAI_WHISPER_AVAILABLE and _openai_whisper_model is None:
        try:
            print(f"Loading openai-whisper '{model_size}' model...")
            _openai_whisper_model = openai_whisper.load_model(model_size)
            print(f"openai-whisper '{model_size}' model loaded successfully")
        except Exception as e:
            print(f"Failed to load openai-whisper {model_size}: {e}")
            if model_size == 'base':
                return get_openai_whisper_model('tiny')
            _openai_whisper_model = None
    return _openai_whisper_model

def get_whisper_model(model_size='small'):
    """Legacy: transformers Whisper (needs torchaudio). Falls back gracefully."""
    global _whisper_model, _whisper_processor
    if WHISPER_TRANSFORMERS_AVAILABLE and _whisper_model is None:
        print(f"Loading transformers Whisper {model_size} model...")
        model_name = f"openai/whisper-{model_size}"
        try:
            _whisper_model = WhisperForConditionalGeneration.from_pretrained(model_name).to(get_device())
            _whisper_processor = WhisperProcessor.from_pretrained(model_name)
            _whisper_model.eval()
            print(f"Transformers Whisper {model_size} model loaded successfully")
        except Exception as e:
            print(f"Failed to load transformers Whisper {model_size}: {e}")
            if model_size == 'small':
                return get_whisper_model('tiny')
            elif model_size == 'tiny':
                return None, None
    return _whisper_model, _whisper_processor

def get_sentence_transformer():
    global _sentence_model
    if SENTENCE_TRANSFORMER_AVAILABLE and _sentence_model is None:
        try:
            print("Loading sentence transformer model...")
            _sentence_model = SentenceTransformer('all-mpnet-base-v2')  # Upgraded to better model for improved embeddings
            print("Sentence transformer loaded successfully")
        except Exception as e:
            print(f"Failed to load sentence transformer: {e}")
            _sentence_model = None
    return _sentence_model

def get_enhanced_hook_model():
    global _enhanced_hook_model, _enhanced_hook_tokenizer
    if ENHANCED_MODELS_AVAILABLE and _enhanced_hook_model is None:
        try:
            print("Loading enhanced hook detection model...")
            model_name = "microsoft/deberta-v3-large"  # Upgraded to larger DeBERTa for better classification accuracy
            _enhanced_hook_model = AutoModelForSequenceClassification.from_pretrained(model_name, num_labels=1).to(get_device())
            _enhanced_hook_tokenizer = AutoTokenizer.from_pretrained(model_name)
            print("Enhanced hook model loaded")
        except Exception as e:
            print(f"Failed to load enhanced hook model: {e}")
    return _enhanced_hook_model, _enhanced_hook_tokenizer

def get_enhanced_relevance_model():
    global _enhanced_relevance_model, _enhanced_relevance_tokenizer
    if ENHANCED_MODELS_AVAILABLE and _enhanced_relevance_model is None:
        try:
            print("Loading enhanced relevance model...")
            # Use distilbert sentiment model — widely compatible across transformers versions
            model_name = "distilbert-base-uncased-finetuned-sst-2-english"
            _enhanced_relevance_model = AutoModelForSequenceClassification.from_pretrained(model_name).to(get_device())
            _enhanced_relevance_tokenizer = AutoTokenizer.from_pretrained(model_name)
            print("Enhanced relevance model loaded")
        except Exception as e:
            print(f"Failed to load enhanced relevance model: {e}")
    return _enhanced_relevance_model, _enhanced_relevance_tokenizer

class _ZeroShotNLI:
    """
    Minimal zero-shot NLI classifier.
    Loaded with specific DistilBert classes to avoid Auto*/pipeline lazy-import
    issues on Windows inside Django.
    """
    def __init__(self, model, tokenizer):
        self.model = model
        self.tokenizer = tokenizer
        self.device = next(model.parameters()).device

    def __call__(self, text, candidate_labels, hypothesis_template="This example is {}.", multi_label=False):
        entail_scores = []
        for label in candidate_labels:
            hypothesis = hypothesis_template.format(label)
            inputs = self.tokenizer(
                text, hypothesis,
                return_tensors='pt', truncation=True,
                max_length=512, padding=True
            ).to(self.device)
            with torch.no_grad():
                logits = self.model(**inputs).logits
            probs = torch.softmax(logits, dim=-1)[0]
            # MNLI label order: 0=contradiction, 1=neutral, 2=entailment
            entail_score = float(probs[2]) if probs.shape[0] == 3 else float(probs[-1])
            entail_scores.append(entail_score)

        if not multi_label:
            total = sum(entail_scores) or 1.0
            scores = [s / total for s in entail_scores]
        else:
            scores = entail_scores

        sorted_pairs = sorted(zip(candidate_labels, scores), key=lambda x: x[1], reverse=True)
        return {
            'labels': [p[0] for p in sorted_pairs],
            'scores': [p[1] for p in sorted_pairs]
        }


def get_zero_shot_classifier():
    """
    Load NLI model using concrete DistilBert classes — bypasses the Auto*/pipeline
    lazy-import mechanism that breaks on Windows inside Django.
    """
    global _zero_shot_classifier
    if _zero_shot_classifier is None:
        try:
            # Import concrete classes, NOT AutoModel/AutoTokenizer, to avoid triggering
            # transformers' lazy 'pipeline' module resolver which fails in Django.
            from transformers import DistilBertTokenizer, DistilBertForSequenceClassification  # noqa: PLC0415
            model_name = "typeform/distilbert-base-uncased-mnli"
            print(f"Loading zero-shot NLI model ({model_name})...")
            _tok = DistilBertTokenizer.from_pretrained(model_name)
            _mdl = DistilBertForSequenceClassification.from_pretrained(model_name)
            _mdl.eval()
            _mdl.to(torch.device("cpu"))
            _zero_shot_classifier = _ZeroShotNLI(_mdl, _tok)
            print("Zero-shot NLI classifier loaded successfully")
        except Exception as e:
            print(f"Failed to load zero-shot classifier: {e}")
            _zero_shot_classifier = None
    return _zero_shot_classifier


def detect_transcript_language(transcript):
    """Detect language of transcript text"""
    if not transcript or len(transcript.strip()) < 10:
        return 'unknown'
    try:
        import langdetect
        lang = langdetect.detect(transcript)
        return lang
    except Exception:
        pass
    try:
        from textblob import TextBlob
        blob = TextBlob(transcript[:500])
        return blob.detect_language()
    except Exception:
        pass
    return 'en'  # Default assumption


def predict_virality(metadata):
    """
    Predict virality score using HuggingFace zero-shot classification
    combined with calibrated video feature analysis.
    
    Returns (virality_score, feature_breakdown)
    """
    features = {}
    
    # --- 1. Video Quality Score (0-100) ---
    width = metadata.get('width', 0)
    height = metadata.get('height', 0)
    fps = metadata.get('fps', 0)
    resolution = width * height
    
    if resolution >= 3840 * 2160:
        res_score = 95
    elif resolution >= 1920 * 1080:
        res_score = 80 + min(15, (resolution - 1920*1080) / (3840*2160 - 1920*1080) * 15)
    elif resolution >= 1280 * 720:
        res_score = 55 + (resolution - 1280*720) / (1920*1080 - 1280*720) * 25
    elif resolution > 0:
        res_score = max(15, resolution / (1280*720) * 55)
    else:
        res_score = 20
    
    fps_score = min(90, (fps / 30) * 80) if fps > 0 else 25
    features['video_quality'] = round(min(100, res_score * 0.7 + fps_score * 0.3), 1)
    
    # --- 2. Duration Score ---
    duration = metadata.get('duration', 0)
    if 15 <= duration <= 60:
        features['duration'] = 82  # Shorts sweet spot
    elif 180 <= duration <= 600:
        features['duration'] = 88  # Standard sweet spot (3-10 min)
    elif 60 < duration < 180:
        features['duration'] = 72
    elif 600 < duration <= 1200:
        features['duration'] = 65
    elif duration > 1200:
        features['duration'] = 45
    else:
        features['duration'] = 35  # Very short (<15s)
    
    # --- 3. Audio Quality ---
    if metadata.get('has_audio', False):
        clarity = metadata.get('audio_clarity', 50)
        noise = metadata.get('noise_level', 50)
        features['audio'] = round(min(100, max(10, clarity * 0.7 + (100 - noise) * 0.3)), 1)
    else:
        features['audio'] = 12  # No audio is a strong negative signal
    
    # --- 4. Content Engagement via HuggingFace Zero-Shot Classification ---
    transcript = metadata.get('transcript', '')
    if transcript and len(transcript.strip()) > 30:
        classifier = get_zero_shot_classifier()
        if classifier:
            try:
                text_sample = transcript[:1024]
                result = classifier(
                    text_sample,
                    candidate_labels=[
                        "highly engaging viral content that people want to share",
                        "interesting informative content worth watching",
                        "average ordinary everyday content",
                        "dull boring unengaging content"
                    ],
                    hypothesis_template="This video contains {}."
                )
                label_scores = dict(zip(result['labels'], result['scores']))
                engagement = (
                    label_scores.get("highly engaging viral content that people want to share", 0) * 100 +
                    label_scores.get("interesting informative content worth watching", 0) * 72 +
                    label_scores.get("average ordinary everyday content", 0) * 38 +
                    label_scores.get("dull boring unengaging content", 0) * 12
                )
                features['engagement'] = round(min(100, engagement), 1)
                print(f"  Zero-shot engagement score: {features['engagement']:.1f}")
            except Exception as e:
                print(f"  Zero-shot classification failed: {e}")
                features['engagement'] = _fallback_engagement(transcript)
        else:
            features['engagement'] = _fallback_engagement(transcript)
    else:
        features['engagement'] = 30  # No transcript = low confidence
    
    # --- 5. Sentiment Analysis ---
    if transcript and len(transcript.strip()) > 30:
        model, tokenizer = get_enhanced_relevance_model()
        if model and tokenizer:
            try:
                inputs = tokenizer(transcript[:512], return_tensors="pt", truncation=True, padding=True).to(get_device())
                with torch.no_grad():
                    outputs = model(**inputs)
                probs = torch.softmax(outputs.logits, dim=1)[0]
                # distilbert-sst-2: 0=negative, 1=positive
                if probs.shape[0] >= 2:
                    sentiment = probs[1].item() * 85 + probs[0].item() * 15
                else:
                    sentiment = probs[-1].item() * 80 + 20
                features['sentiment'] = round(min(100, sentiment), 1)
            except Exception as e:
                print(f"  Sentiment analysis failed: {e}")
                features['sentiment'] = 52
        else:
            features['sentiment'] = 52
    else:
        features['sentiment'] = 50
    
    # --- 6. Hook Strength (from CV analysis) ---
    features['hook'] = round(metadata.get('hook_score', 50), 1)
    
    # --- 7. Pacing/Editing ---
    features['pacing'] = round(metadata.get('pacing_score', 50), 1)
    
    # --- 8. Content Type Bonus ---
    content_type = metadata.get('content_type', 'unknown')
    type_bonuses = {
        'comedy': 7, 'music': 6, 'dancing': 5, 'sports': 5,
        'singing': 5, 'tutorial': 3, 'educational': 3,
        'vlogging': 2, 'fighting': 2, 'interview': 1, 'unknown': 0
    }
    features['type_bonus'] = type_bonuses.get(content_type, 0)
    
    # --- 9. Language Bonus ---
    language = metadata.get('language', 'unknown')
    features['lang_bonus'] = 4 if language in ['en', 'English'] else 2 if language != 'unknown' else 0
    
    # --- WEIGHTED COMBINATION ---
    weights = {
        'video_quality': 0.10,
        'duration': 0.07,
        'audio': 0.13,
        'engagement': 0.25,
        'sentiment': 0.08,
        'hook': 0.18,
        'pacing': 0.12,
    }
    
    # Weighted sum of features (these sum to ~0.93, leaving room for bonuses)
    base_score = sum(features.get(k, 50) * weights[k] for k in weights)
    # Add type and language bonuses
    final_score = min(100, max(0, base_score + features['type_bonus'] + features['lang_bonus']))
    
    return round(final_score, 1), features


def _fallback_engagement(transcript):
    """Fallback engagement scoring when zero-shot model is unavailable"""
    words = transcript.split()
    word_count = len(words)
    unique_ratio = len(set(w.lower() for w in words)) / max(1, word_count)

    # Strong engagement / virality signal words
    high_engagement = ['amazing', 'incredible', 'secret', 'shocking', 'unbelievable',
                       'never', 'nobody', 'hidden', 'exposed', 'revealed', 'viral',
                       'must watch', 'you wont believe', 'changed my life', 'blew my mind']
    mid_engagement = ['how to', 'why', 'best', 'top', 'learn', 'discover', 'new',
                      'first', 'last', 'free', 'easy', 'simple', 'fast', 'guide',
                      'tips', 'tricks', 'hack', 'pro tip', 'ultimate', 'complete']
    topic_words = ['ai', 'money', 'business', 'health', 'fitness', 'relationship',
                   'success', 'motivation', 'funny', 'scary', 'challenge', 'trend']

    transcript_lower = transcript.lower()
    high_hits = sum(1 for w in high_engagement if w in transcript_lower)
    mid_hits = sum(1 for w in mid_engagement if w in transcript_lower)
    topic_hits = sum(1 for w in topic_words if w in transcript_lower)

    # Has questions? (curiosity driver)
    question_count = transcript.count('?')
    exclaim_count = min(5, transcript.count('!'))  # Up to 5

    score = 30
    score += min(18, unique_ratio * 22)         # Vocabulary diversity
    score += min(12, word_count / 60)            # Content density
    score += min(20, high_hits * 7)              # High-impact words
    score += min(12, mid_hits * 2)               # Mid-impact words
    score += min(8, topic_hits * 2)              # Trending topics
    score += min(10, question_count * 3)         # Questions drive curiosity
    score += min(5, exclaim_count * 1)           # Excitement markers

    return round(min(95, score), 1)


def map_to_youtube_category(content_type, transcript=''):
    """Map detected content type to YouTube category"""
    category_map = {
        'singing': 'Music',
        'music': 'Music',
        'dancing': 'Entertainment',
        'comedy': 'Comedy',
        'sports': 'Sports',
        'fighting': 'Sports',
        'tutorial': 'Howto & Style',
        'educational': 'Education',
        'vlogging': 'People & Blogs',
        'interview': 'People & Blogs',
        'gaming': 'Gaming',
        'news': 'News & Politics',
        'travel': 'Travel & Events',
        'cooking': 'Howto & Style',
        'beauty': 'Howto & Style',
        'tech': 'Science & Technology',
        'unknown': 'Entertainment',
    }
    return category_map.get(content_type, 'Entertainment')


def generate_smart_recommendations(features, metadata):
    """Generate personalised recommendations via Gemini API, with static fallback."""
    gemini_recs = _gemini_recommendations(features, metadata)
    if gemini_recs:
        return gemini_recs
    return _static_recommendations(features, metadata)


def _gemini_recommendations(features, metadata):
    """Ask Gemini to generate 4-6 specific, personalised recommendations."""
    import urllib.request as _ur

    w   = metadata.get('width', 0)
    h   = metadata.get('height', 0)
    dur = metadata.get('duration', 0)
    ct  = metadata.get('content_type', 'unknown')
    fps = metadata.get('fps', 0)
    transcript = (metadata.get('transcript', '') or '')[:600]

    prompt = f"""You are a YouTube growth expert. A creator just uploaded a video. Based on the analysis below, give exactly 5 specific, personalised, actionable recommendations to improve viral potential.

VIDEO ANALYSIS:
- Resolution: {w}x{h}, FPS: {fps:.0f}
- Duration: {dur:.0f}s, Content type: {ct}
- Has audio: {metadata.get('has_audio', False)}, Audio clarity: {features.get('audio', 0):.0f}/100
- Hook strength (first 5s): {features.get('hook', 0):.0f}/100
- Editing pace score: {features.get('pacing', 0):.0f}/100
- Engagement score: {features.get('engagement', 0):.0f}/100
- Sentiment score: {features.get('sentiment', 0):.0f}/100
- Video quality score: {features.get('video_quality', 0):.0f}/100
- Presentation/lighting: {metadata.get('presentation_score', 50):.0f}/100
- Transcript excerpt: "{transcript}"

Return ONLY a JSON array of exactly 5 objects. No markdown. No explanation. Each object must have these exact keys:
- "category": short label (e.g. "Hook", "Audio", "Editing", "Thumbnail", "SEO", "Content", "Production")
- "priority": one of "critical", "high", "medium", "low"
- "title": concise title (5-8 words)
- "detail": specific observation about THIS video (1-2 sentences, reference actual numbers)
- "action": concrete step the creator should take (1-2 sentences)

Make recommendations specific to this video's actual numbers, NOT generic advice."""

    payload = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.7, "maxOutputTokens": 1024}
    }).encode('utf-8')

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.5-flash-lite:generateContent?key=AIzaSyBIZehOTzySaPASwlEG36KvJvFG6M9Hs5w"
    )
    try:
        req = _ur.Request(url, data=payload, headers={'Content-Type': 'application/json'}, method='POST')
        with _ur.urlopen(req, timeout=30) as resp:
            raw = json.loads(resp.read().decode('utf-8'))
        text = raw['candidates'][0]['content']['parts'][0]['text'].strip()
        # Strip markdown code fences
        text = re.sub(r'^```[a-z]*\n?', '', text, flags=re.IGNORECASE)
        text = re.sub(r'\n?```$', '', text)
        recs = json.loads(text)
        if not isinstance(recs, list):
            raise ValueError("Expected a JSON array")
        # Normalise and validate each entry
        valid = []
        priority_order = {'critical': 0, 'high': 1, 'medium': 2, 'low': 3}
        icon_map = {
            'hook': '🎯', 'audio': '🎤', 'editing': '✂️', 'thumbnail': '🖼️',
            'seo': '🔍', 'content': '💡', 'production': '🎬', 'video quality': '📹',
            'duration': '⏱️', 'tone': '😊', 'overall': '🌟',
        }
        for r in recs:
            if not all(k in r for k in ('category', 'priority', 'title', 'detail', 'action')):
                continue
            cat_lower = r['category'].lower()
            r['icon'] = next((v for k, v in icon_map.items() if k in cat_lower), '📌')
            r['priority'] = r['priority'] if r['priority'] in priority_order else 'medium'
            valid.append(r)
        valid.sort(key=lambda x: priority_order.get(x['priority'], 99))
        print(f"  [Gemini recs] Generated {len(valid)} recommendations")
        return valid if valid else None
    except Exception as e:
        print(f"  [Gemini recs] API failed: {e} — using static fallback")
        return None


def _static_recommendations(features, metadata):
    """Static fallback recommendations when Gemini API is unavailable."""
    recommendations = []

    if features.get('video_quality', 0) < 70:
        w = metadata.get('width', 0)
        h = metadata.get('height', 0)
        recommendations.append({
            'category': 'Video Quality', 'icon': '📹', 'priority': 'high',
            'title': 'Upgrade Video Resolution',
            'detail': f'Current resolution ({w}x{h}) is below 1080p. Higher resolution increases viewer retention by 15-25%.',
            'action': 'Record in at least 1080p (1920x1080). Use good lighting and a tripod for stability.'
        })

    if features.get('audio', 0) < 50:
        if not metadata.get('has_audio', False):
            recommendations.append({
                'category': 'Audio', 'icon': '🎤', 'priority': 'critical',
                'title': 'Add Audio Track',
                'detail': 'Your video has no audio. Videos with clear audio get 2-3x more engagement on YouTube.',
                'action': 'Add voiceover narration, background music, or record with a dedicated microphone.'
            })
        else:
            recommendations.append({
                'category': 'Audio', 'icon': '🔊', 'priority': 'high',
                'title': 'Improve Audio Clarity',
                'detail': 'Audio noise level is high. Clear audio is the #1 factor in viewer retention after the first 10 seconds.',
                'action': 'Use an external mic, reduce background noise, and normalize audio levels in post-production.'
            })

    if features.get('hook', 0) < 65:
        recommendations.append({
            'category': 'Hook', 'icon': '🎯', 'priority': 'high',
            'title': 'Strengthen Your Opening Hook',
            'detail': 'The first 3-5 seconds determine if viewers stay. Your opening needs more visual or verbal impact.',
            'action': 'Start with a surprising fact, a bold question, fast action, or flash a preview of the best moment.'
        })

    if features.get('engagement', 0) < 55:
        recommendations.append({
            'category': 'Content', 'icon': '💡', 'priority': 'high',
            'title': 'Boost Content Engagement',
            'detail': 'Content engagement is below average. Viral content has emotional triggers, novelty, or strong practical value.',
            'action': 'Add storytelling, ask direct questions to viewers, create curiosity gaps, or include unexpected twists.'
        })
    elif features.get('engagement', 0) < 70:
        recommendations.append({
            'category': 'Content', 'icon': '💡', 'priority': 'medium',
            'title': 'Enhance Content Value',
            'detail': 'Content is decent but could be more compelling.',
            'action': 'Include personal stories, data-backed claims, or demonstrate something surprising.'
        })

    if features.get('pacing', 0) < 60:
        recommendations.append({
            'category': 'Editing', 'icon': '✂️', 'priority': 'medium',
            'title': 'Optimize Editing Pace',
            'detail': 'Editing pace is below ideal. Aim for 6-12 cuts per minute.',
            'action': 'Add jump cuts, B-roll footage, text overlays, and zoom effects to maintain visual interest.'
        })

    dur = metadata.get('duration', 0)
    if features.get('duration', 0) < 65:
        if dur < 15:
            recommendations.append({
                'category': 'Duration', 'icon': '⏱️', 'priority': 'medium',
                'title': 'Video Too Short',
                'detail': f'At {dur:.0f}s, the video is very short.',
                'action': 'Expand to YouTube Shorts (15-60s) or standard length (3-10 min).'
            })
        elif dur > 1200:
            recommendations.append({
                'category': 'Duration', 'icon': '⏱️', 'priority': 'medium',
                'title': 'Consider Shorter Format',
                'detail': f'At {dur/60:.0f} minutes, viewer drop-off risk is high.',
                'action': 'Break into 5-10 minute segments or create a shorter highlight version.'
            })

    if metadata.get('presentation_score', 50) < 60:
        recommendations.append({
            'category': 'Production', 'icon': '🎬', 'priority': 'medium',
            'title': 'Improve Lighting & Stability',
            'detail': 'Your video has lighting or stability issues that reduce perceived quality.',
            'action': 'Use ring lights or natural window light. Mount your camera on a tripod or gimbal.'
        })

    priority_order = {'critical': 0, 'high': 1, 'medium': 2, 'low': 3}
    recommendations.sort(key=lambda r: priority_order.get(r['priority'], 99))

    if not recommendations:
        recommendations.append({
            'category': 'Overall', 'icon': '🌟', 'priority': 'info',
            'title': 'Excellent Video - Ready to Publish!',
            'detail': 'Your video scores well across all metrics.',
            'action': 'Research trending keywords, create a compelling thumbnail, and post during peak hours (2-4 PM EST).'
        })

    return recommendations


# AUTHENTICATION VIEWS
def home(request):
    return render(request, 'home.html')

def signup(request):
    return render(request, 'signup.html')

def login_page(request):
    return render(request, 'login.html')

@require_http_methods(["POST"])
def signup_ajax(request):
    try:
        data = json.loads(request.body)
        username = data.get('username', '').strip()
        email = data.get('email', '').strip()
        password = data.get('password', '').strip()
        first_name = data.get('first_name', '').strip()
        last_name = data.get('last_name', '').strip()
        
        errors = {}
        if not username:
            errors['username'] = 'Username is required'
        elif len(username) < 3:
            errors['username'] = 'Username must be at least 3 characters'
        elif User.objects.filter(username=username).exists():
            errors['username'] = 'Username already exists'
        
        if not email:
            errors['email'] = 'Email is required'
        elif '@' not in email:
            errors['email'] = 'Please enter a valid email'
        elif User.objects.filter(email=email).exists():
            errors['email'] = 'Email already registered'
        
        if not password:
            errors['password'] = 'Password is required'
        elif len(password) < 8:
            errors['password'] = 'Password must be at least 8 characters'
        
        if not first_name:
            errors['first_name'] = 'First name is required'
        
        if not last_name:
            errors['last_name'] = 'Last name is required'
        
        if errors:
            return JsonResponse({'success': False, 'errors': errors}, status=400)
        
        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name
        )
        
        return JsonResponse({
            'success': True,
            'message': 'Account created successfully'
        }, status=201)
    
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'errors': {'general': 'Invalid request format'}
        }, status=400)
    
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JsonResponse({
            'success': False,
            'errors': {'general': 'An error occurred while creating your account. Please try again.'}
        }, status=500)

@require_http_methods(["POST"])
def login_ajax(request):
    try:
        data = json.loads(request.body)
        username = data.get('username', '').strip()
        password = data.get('password', '').strip()
        
        if not username or not password:
            return JsonResponse({
                'success': False,
                'error': 'Username and password are required'
            }, status=400)
        
        user = None
        if '@' in username:
            try:
                user_obj = User.objects.get(email=username)
                user = authenticate(request, username=user_obj.username, password=password)
            except User.DoesNotExist:
                pass
        else:
            user = authenticate(request, username=username, password=password)
        
        if user is not None:
            login(request, user)
            return JsonResponse({
                'success': True,
                'message': 'Login successful',
                'redirect_url': '/'
            }, status=200)
        else:
            return JsonResponse({
                'success': False,
                'error': 'Invalid username or password'
            }, status=401)
    
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': 'Invalid request format'
        }, status=400)
    
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JsonResponse({
            'success': False,
            'error': 'An error occurred during login. Please try again.'
        }, status=500)

def logout_view(request):
    logout(request)
    return redirect('home')


# ── GEMINI QUICK PREDICT ──────────────────────────────────────────────────────
@login_required
@require_http_methods(["POST"])
def gemini_virality_predict(request):
    """Predict virality from video metadata using Gemini AI (server-side call)."""
    import urllib.request
    import urllib.error
    import base64
    from django.conf import settings as django_settings

    GEMINI_API_KEY = getattr(django_settings, 'GEMINI_API_KEY', '')
    if not GEMINI_API_KEY:
        return JsonResponse({'success': False, 'error': 'Gemini API key not configured.'}, status=500)

    title       = request.POST.get('title', '').strip()
    description = request.POST.get('description', '').strip()
    language    = request.POST.get('language', 'English').strip()
    thumbnail   = request.FILES.get('thumbnail')

    if not title:
        return JsonResponse({'success': False, 'error': 'Video title is required.'}, status=400)

    # Format duration
    try:
        total_secs = int(request.POST.get('length', '0') or '0')
        mins = total_secs // 60
        secs = total_secs % 60
        duration_str = f"{mins}m {secs}s" if total_secs > 0 else "Not specified"
    except (ValueError, TypeError):
        duration_str = "Not specified"

    prompt_text = (
        "You are an expert YouTube algorithm analyst with deep knowledge of viral content patterns.\n\n"
        "Predict the virality score (0-100) for a YouTube video based on the metadata below.\n\n"
        "Scoring guide:\n"
        "  0-25 : Very low — niche or poor title, unappealing content\n"
        "  26-50: Below average — some appeal but missing key virality factors\n"
        "  51-70: Average to good — decent engagement potential\n"
        "  71-85: High viral potential — strong title, optimal length, broad appeal\n"
        "  86-100: Potential viral hit — exceptional title, perfect format, massive appeal\n\n"
        f"Title      : {title}\n"
        f"Description: {description if description else 'Not provided'}\n"
        f"Duration   : {duration_str}\n"
        f"Language   : {language}\n"
        f"Thumbnail  : {'Provided — judge its visual appeal from the attached image' if thumbnail else 'Not provided'}\n\n"
        "Key factors to weigh: title click-through potential, emotional trigger words, keyword strength, "
        "description quality and SEO, optimal video length for format, language audience size, "
        "thumbnail contrast and curiosity gap.\n\n"
        "Respond ONLY with valid JSON (no markdown, no extra text):\n"
        '{"virality_score": <integer 0-100>, "reason": "<one concise sentence, max 18 words>"}'
    )

    parts = [{"text": prompt_text}]

    if thumbnail:
        try:
            thumb_bytes = thumbnail.read()
            thumb_b64   = base64.b64encode(thumb_bytes).decode('utf-8')
            mime_type   = thumbnail.content_type or 'image/jpeg'
            parts.insert(0, {"inline_data": {"mime_type": mime_type, "data": thumb_b64}})
        except Exception:
            pass  # Continue without thumbnail if read fails

    payload = json.dumps({
        "contents": [{"parts": parts}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 150},
    }).encode('utf-8')

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.5-flash-lite:generateContent?key={GEMINI_API_KEY}"
    )

    try:
        req = urllib.request.Request(
            url, data=payload,
            headers={'Content-Type': 'application/json'},
            method='POST'
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            result = json.loads(resp.read().decode('utf-8'))

        raw = result['candidates'][0]['content']['parts'][0]['text'].strip()

        # Extract JSON even if Gemini wraps it in markdown fences
        json_match = re.search(r'\{[^{}]+\}', raw, re.DOTALL)
        if not json_match:
            return JsonResponse({'success': False, 'error': 'Could not parse AI response.'}, status=500)

        prediction = json.loads(json_match.group())
        score  = max(0, min(100, int(round(float(prediction.get('virality_score', 50))))))
        reason = str(prediction.get('reason', ''))[:220]
        return JsonResponse({'success': True, 'virality_score': score, 'reason': reason})

    except urllib.error.HTTPError as exc:
        return JsonResponse(
            {'success': False, 'error': f'Gemini API error ({exc.code}). Please try again.'}, status=500
        )
    except Exception:
        return JsonResponse({'success': False, 'error': 'Prediction failed. Please try again.'}, status=500)
# ─────────────────────────────────────────────────────────────────────────────
def enhanced_analyze_audio(video_path):
    """
    Comprehensive audio analysis with accurate transcription.
    Priority order for speech-to-text:
      1. openai-whisper (pip install openai-whisper) -- best accuracy
      2. SpeechRecognition (Google Web Speech API) -- good fallback
      3. transformers Whisper (needs torchaudio) -- legacy
    """
    try:
        if not MOVIEPY_AVAILABLE:
            return {'has_audio': False, 'error': 'moviepy not available'}
        
        video = VideoFileClip(video_path)
        has_audio = video.audio is not None
        
        audio_analysis = {
            'has_audio': has_audio,
            'audio_quality': 'Unknown',
            'transcript': '',
            'clarity_score': 0,
            'noise_level': 0,
            'stt_method': 'none'
        }
        
        if not has_audio:
            video.close()
            audio_analysis['warning'] = "No audio track detected in video"
            return audio_analysis
        
        # Extract audio to WAV
        audio_path = video_path.replace('.mp4', '_temp_audio.wav')
        try:
            video.audio.write_audiofile(audio_path, codec='pcm_s16le', fps=16000, verbose=False, logger=None)
        except Exception as e:
            print(f"moviepy audio extraction failed: {e}")
            # Try with ffmpeg directly
            try:
                import subprocess
                ffmpeg_exe = os.environ.get("IMAGEIO_FFMPEG_EXE", "ffmpeg")
                subprocess.run([
                    ffmpeg_exe, '-i', video_path, '-vn', '-acodec', 'pcm_s16le',
                    '-ar', '16000', '-ac', '1', '-y', audio_path
                ], capture_output=True, timeout=120)
            except Exception as e2:
                print(f"ffmpeg direct extraction also failed: {e2}")
                video.close()
                audio_analysis['warning'] = f"Audio extraction failed: {e}"
                return audio_analysis
        
        video.close()
        
        try:
            # Audio quality analysis — try librosa first, fall back to wave/numpy
            y = None
            sample_rate = 16000
            clarity_score = 50
            noise_level = 40

            try:
                y, sample_rate = librosa.load(audio_path, sr=None)
                rms = librosa.feature.rms(y=y)
                avg_rms = float(np.mean(rms))
                spectral_flatness = librosa.feature.spectral_flatness(y=y)
                avg_flatness = float(np.mean(spectral_flatness))
                noise_level = avg_flatness * 100
                clarity_score = min(100, (avg_rms / 0.1) * (1 - avg_flatness) * 100) if avg_rms > 0 else 0
                print("  [Audio] librosa quality analysis OK")
            except Exception as librosa_err:
                print(f"  [Audio] librosa failed ({librosa_err}), using wave fallback")
                try:
                    import wave
                    import struct
                    with wave.open(audio_path, 'rb') as wf:
                        sample_rate = wf.getframerate()
                        n_frames = wf.getnframes()
                        raw = wf.readframes(min(n_frames, sample_rate * 30))  # first 30s
                    fmt = f"{len(raw) // 2}h"
                    samples = np.array(struct.unpack(fmt, raw[:len(raw) - len(raw) % 2]), dtype=np.float32)
                    samples /= 32768.0
                    avg_rms = float(np.sqrt(np.mean(samples ** 2)))
                    # Simple noise estimate: ratio of low-energy frames
                    frame_size = 512
                    frames = [samples[i:i+frame_size] for i in range(0, len(samples) - frame_size, frame_size)]
                    if frames:
                        rms_vals = np.array([np.sqrt(np.mean(f**2)) for f in frames])
                        noise_level = float(np.mean(rms_vals < 0.01) * 100)
                    clarity_score = min(100, avg_rms * 500)
                    y = samples  # keep for whisper-compatible usage
                    print(f"  [Audio] wave fallback OK: rms={avg_rms:.4f}")
                except Exception as wave_err:
                    print(f"  [Audio] wave fallback also failed: {wave_err}")

            audio_analysis['noise_level'] = noise_level
            if clarity_score > 70 and noise_level < 30:
                audio_analysis['audio_quality'] = 'Excellent'
            elif clarity_score > 70:
                audio_analysis['audio_quality'] = 'Good'
            elif clarity_score > 40:
                audio_analysis['audio_quality'] = 'Fair'
            else:
                audio_analysis['audio_quality'] = 'Poor'
            audio_analysis['clarity_score'] = clarity_score
            
            # ──── TRANSCRIPTION ────
            transcript = ""
            
            # Method 1: openai-whisper (best accuracy, runs locally)
            if not transcript and OPENAI_WHISPER_AVAILABLE:
                try:
                    print("  [STT] Trying openai-whisper...")
                    wh_model = get_openai_whisper_model('base')
                    if wh_model is not None:
                        # Load WAV using stdlib wave module — no scipy, no ffmpeg needed.
                        whisper_audio = None
                        try:
                            import wave as _wv
                            import math as _math
                            with _wv.open(audio_path, 'rb') as _wf:
                                _sr       = _wf.getframerate()
                                _nch      = _wf.getnchannels()
                                _sw       = _wf.getsampwidth()
                                _nframes  = _wf.getnframes()
                                _raw      = _wf.readframes(_nframes)
                            # Convert raw bytes → float32
                            if _sw == 2:
                                _samp = np.frombuffer(_raw, dtype=np.int16).astype(np.float32) / 32768.0
                            elif _sw == 4:
                                _samp = np.frombuffer(_raw, dtype=np.int32).astype(np.float32) / 2147483648.0
                            else:
                                _samp = np.frombuffer(_raw, dtype=np.uint8).astype(np.float32) / 128.0 - 1.0
                            # Mix multi-channel to mono
                            if _nch > 1:
                                _samp = _samp.reshape(-1, _nch).mean(axis=1)
                            # Resample to 16 kHz (whisper requirement)
                            if _sr != 16000:
                                _ratio   = _sr / 16000.0
                                _new_len = int(_math.ceil(len(_samp) / _ratio))
                                _idx     = np.clip((np.arange(_new_len) * _ratio).astype(np.int64), 0, len(_samp) - 1)
                                _samp    = _samp[_idx]
                            whisper_audio = _samp
                            print(f"  [STT] Audio loaded via wave: {len(whisper_audio)} samples at 16kHz")
                        except Exception as _wav_err:
                            print(f"  [STT] wave load failed ({_wav_err}), skipping whisper")

                        if whisper_audio is not None:
                            result = wh_model.transcribe(
                                whisper_audio,
                                fp16=False,
                                language=None,
                                beam_size=5,
                                best_of=3,
                                temperature=0.0,
                            )
                            transcript = result.get('text', '').strip()
                            detected_lang = result.get('language', 'unknown')
                            audio_analysis['detected_language'] = detected_lang
                            if transcript:
                                audio_analysis['stt_method'] = 'openai-whisper'
                                print(f"  [STT] openai-whisper OK: {len(transcript)} chars, lang={detected_lang}")
                except Exception as e:
                    print(f"  [STT] openai-whisper failed: {e}")
            
            # Method 2: SpeechRecognition (Google Web Speech API -- free, online)
            if not transcript and SPEECH_RECOGNITION_AVAILABLE:
                try:
                    print("  [STT] Trying SpeechRecognition (Google)...")
                    recognizer = sr_lib.Recognizer()
                    # Process in chunks for long audio
                    audio_duration = len(y) / sample_rate
                    chunk_duration = 55  # Google API limit ~60s per request
                    
                    chunks_text = []
                    for start_sec in range(0, int(audio_duration), chunk_duration):
                        end_sec = min(start_sec + chunk_duration, audio_duration)
                        with sr_lib.AudioFile(audio_path) as source:
                            audio_chunk = recognizer.record(source, offset=start_sec, duration=end_sec - start_sec)
                        try:
                            chunk_text = recognizer.recognize_google(audio_chunk)
                            chunks_text.append(chunk_text)
                        except sr_lib.UnknownValueError:
                            pass  # No speech in this chunk
                        except sr_lib.RequestError as re:
                            print(f"  [STT] Google API error: {re}")
                            break
                    
                    transcript = ' '.join(chunks_text).strip()
                    if transcript:
                        audio_analysis['stt_method'] = 'speech_recognition'
                        print(f"  [STT] SpeechRecognition OK: {len(transcript)} chars")
                except Exception as e:
                    print(f"  [STT] SpeechRecognition failed: {e}")
            
            # Method 3: Legacy transformers Whisper (needs torchaudio)
            if not transcript and WHISPER_TRANSFORMERS_AVAILABLE:
                try:
                    print("  [STT] Trying transformers Whisper...")
                    wh_model, wh_processor = get_whisper_model()
                    if wh_model and wh_processor:
                        input_features = wh_processor(y, sampling_rate=sample_rate, return_tensors="pt").input_features.to(get_device())
                        predicted_ids = wh_model.generate(input_features, num_beams=5, max_length=2000)
                        transcript = wh_processor.batch_decode(predicted_ids, skip_special_tokens=True)[0].strip()
                        if transcript:
                            audio_analysis['stt_method'] = 'transformers_whisper'
                            print(f"  [STT] transformers Whisper OK: {len(transcript)} chars")
                except Exception as e:
                    print(f"  [STT] transformers Whisper failed: {e}")
            
            if not transcript:
                print("  [STT] All transcription methods failed or returned empty text")
            
            audio_analysis['transcript'] = transcript
            
        finally:
            if os.path.exists(audio_path):
                os.remove(audio_path)
        
        return audio_analysis
        
    except Exception as e:
        print(f"Audio analysis error: {e}")
        import traceback
        traceback.print_exc()
        return {'has_audio': False, 'error': str(e)}

def enhanced_analyze_hook(video_path, transcript="", fps=30, frame_count=0):
    """Enhanced hook detection using multiple accurate models"""
    try:
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return 50, {'verdict': 'Could not open video'}
        
        # Analyze first 5-10 seconds for hook
        hook_duration = min(10, frame_count / fps) if fps > 0 else 5
        hook_frames = []
        
        # Sample frames from first hook_duration seconds
        sample_rate = max(1, int(fps / 2))
        for i in range(0, int(hook_duration * fps), sample_rate):
            cap.set(cv2.CAP_PROP_POS_FRAMES, i)
            ret, frame = cap.read()
            if ret:
                hook_frames.append(Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)))
        
        cap.release()
        
        if not hook_frames:
            return 50, {'verdict': 'No frames extracted'}
        
        # Use CLIP or BLIP to analyze visual hook
        visual_hook_score = 50  # Default fallback
        model, processor = get_clip_model()
        if model and processor:
            # Improved prompts for better classification accuracy
            texts = [
                "highly engaging video opening with action or surprise",
                "boring static image without interest",
                "dynamic action scene that grabs attention",
                "text overlay with compelling hook question",
                "average video start without strong pull"
            ]
            inputs = processor(text=texts, images=hook_frames, return_tensors="pt", padding=True).to(get_device())
            with torch.no_grad():
                outputs = model(**inputs)
            logits_per_image = outputs.logits_per_image
            probs = logits_per_image.softmax(dim=1)
            # Weighted average: emphasize positive hooks
            visual_hook_score = (probs[:, 0].mean() * 0.4 + probs[:, 2].mean() * 0.3 + probs[:, 3].mean() * 0.3).item() * 100
        else:
            # Improved fallback: use optical flow for motion detection
            print("Using fallback for hook analysis")
            cap = cv2.VideoCapture(video_path)
            prev_gray = None
            motion = 0
            frame_count_fallback = 0
            for _ in range(min(30, int(hook_duration * fps))):  # More samples for accuracy
                ret, frame = cap.read()
                if not ret:
                    break
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                if prev_gray is not None:
                    diff = cv2.absdiff(gray, prev_gray)
                    motion += float(np.mean(diff))
                    frame_count_fallback += 1
                prev_gray = gray
            cap.release()
            visual_hook_score = min(100, (motion / max(1, frame_count_fallback)) * 5) if motion else 50
        
        # Text hook analysis using keyword/pattern detection (more reliable than untrained model)
        text_hook_score = 50
        if transcript:
            transcript_lower = transcript.lower()
            first_sentence = transcript_lower.split('.')[0] if '.' in transcript_lower else transcript_lower[:100]
            
            # Check for strong hook patterns in opening text
            hook_patterns = {
                'question': ['?', 'how', 'why', 'what if', 'did you know', 'have you ever'],
                'urgency': ['right now', 'today', 'immediately', 'stop', 'wait', 'listen'],
                'curiosity': ['secret', 'never', 'shocking', 'unbelievable', 'nobody', 'hidden'],
                'value': ['how to', 'learn', 'best', 'top', 'easy', 'free', 'guide'],
                'emotion': ['amazing', 'incredible', 'insane', 'beautiful', 'worst', 'changed my life']
            }
            
            hook_hits = 0
            for category, patterns in hook_patterns.items():
                for pattern in patterns:
                    if pattern in first_sentence:
                        hook_hits += 1
            
            text_hook_score = min(95, 35 + hook_hits * 10)
        
        # Combine scores with appropriate weighting
        hook_score = (visual_hook_score * 0.6 + text_hook_score * 0.4) if transcript else visual_hook_score
        confidence = 0.85 if model else 0.65  # Higher confidence with models
        
        verdict = "Strong hook" if hook_score > 80 else "Moderate hook" if hook_score > 60 else "Weak hook"
        
        return hook_score, {'verdict': verdict, 'confidence': confidence}
        
    except Exception as e:
        print(f"Hook analysis error: {e}")
        return 60, {'verdict': 'Basic analysis - moderate hook assumed', 'confidence': 0.5}

def enhanced_analyze_presentation(video_path, fps, frame_count):
    """Analyze presentation quality: resolution, lighting, stability"""
    try:
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return 50, {'summary': 'Could not open video'}
        
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        resolution_score = min(100, (width * height / (1920 * 1080)) * 100)
        
        # Sample frames for lighting and stability
        prev_frame = None
        lighting_scores = []
        stability_scores = []
        contrast_scores = []  # Added contrast for better quality assessment
        sample_count = min(30, frame_count // int(fps * 3))  # More frequent sampling for accuracy
        for i in range(0, frame_count, max(1, frame_count // sample_count)):
            cap.set(cv2.CAP_PROP_POS_FRAMES, i)
            ret, frame = cap.read()
            if not ret:
                continue
            
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            lighting = np.mean(gray)
            lighting_scores.append(lighting)
            
            # Contrast via std dev
            contrast = np.std(gray)
            contrast_scores.append(contrast)
            
            if prev_frame is not None:
                diff = cv2.absdiff(gray, prev_gray)
                stability = 100 - (np.mean(diff) / 255 * 100)
                stability_scores.append(stability)
            prev_gray = gray
            prev_frame = frame
        
        cap.release()
        
        avg_lighting = np.mean(lighting_scores)
        lighting_score = min(100, max(0, (avg_lighting - 50) / (200 - 50) * 100))
        
        avg_contrast = np.mean(contrast_scores)
        contrast_score = min(100, (avg_contrast / 50) * 100)  # Ideal contrast around 50-80
        
        avg_stability = np.mean(stability_scores) if stability_scores else 50
        presentation_score = (resolution_score * 0.3 + lighting_score * 0.25 + avg_stability * 0.25 + contrast_score * 0.2)
        
        summary = f"Resolution: {width}x{height}, Lighting: {avg_lighting:.1f}, Stability: {avg_stability:.1f}%, Contrast: {avg_contrast:.1f}"
        
        return presentation_score, {'summary': summary, 'resolution': f"{width}x{height}", 'lighting': avg_lighting, 'stability': avg_stability, 'contrast': avg_contrast}
        
    except Exception as e:
        print(f"Presentation analysis error: {e}")
        return 50, {'summary': 'Analysis failed'}

def enhanced_analyze_visual_edits(video_path, fps, frame_count):
    """Analyze visual edits: pacing, cut frequency"""
    try:
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return 50, {'pace': 'Unknown'}
        
        prev_frame = None
        edit_count = 0
        threshold = 25  # Adjusted threshold for better cut detection
        scene_changes = []  # Track timestamps
        
        for i in range(frame_count):
            ret, frame = cap.read()
            if not ret:
                break
            
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            if prev_frame is not None:
                hist1 = cv2.calcHist([prev_gray], [0], None, [256], [0, 256])
                hist2 = cv2.calcHist([gray], [0], None, [256], [0, 256])
                diff = cv2.compareHist(hist1, hist2, cv2.HISTCMP_CHISQR)
                if diff > threshold:  # Used histogram comparison for more accurate cut detection
                    edit_count += 1
                    scene_changes.append(i / fps)
            prev_gray = gray
            prev_frame = frame
        
        cap.release()
        
        duration = frame_count / fps if fps > 0 else 1
        edits_per_minute = (edit_count / duration) * 60
        # Adjusted scoring: penalize too many edits (>20/min) for over-editing
        visual_score = min(100, max(40, 100 - abs(edits_per_minute - 9) * 10))  # Ideal 6-12 edits/min
        
        pace = "Fast-paced" if edits_per_minute > 12 else "Moderate" if edits_per_minute > 4 else "Slow"
        
        return visual_score, {'pace': pace, 'edits_per_minute': edits_per_minute, 'edit_count': edit_count, 'scene_changes': scene_changes}
        
    except Exception as e:
        print(f"Visual edits analysis error: {e}")
        return 50, {'pace': 'Analysis failed'}

def enhanced_analyze_content(transcript, video_path, duration):
    """Analyze content quality from transcript"""
    try:
        if not transcript:
            return 50, {'topic': 'No transcript'}
        
        model = get_sentence_transformer()
        content_score = 50
        topic = "General"
        word_count = len(transcript.split())
        density = word_count / duration if duration > 0 else 0
        
        if model:
            # Improved usage: compute semantic diversity
            sentences = re.split(r'(?<!\w\.\w.)(?<![A-Z][a-z]\.)(?<=\.|\?)\s', transcript)
            if len(sentences) > 1:
                embeddings = model.encode(sentences)
                similarities = np.inner(embeddings, embeddings)
                avg_similarity = np.mean(similarities[np.triu_indices_from(similarities, k=1)])
                diversity = 1 - avg_similarity
                content_score = min(100, (density * 15 + diversity * 50 + (word_count / 500) * 35))  # Balanced scoring
        
        # Use BLIP for video captioning to infer topic if no transcript
        if not transcript or len(transcript) < 50:
            blip_model, blip_processor = get_blip_model()
            if blip_model and blip_processor:
                cap = cv2.VideoCapture(video_path)
                frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, frame_count // 2))  # Middle frame
                ret, frame = cap.read()
                if ret:
                    image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                    inputs = blip_processor(images=image, return_tensors="pt").to(get_device())
                    with torch.no_grad():
                        generated_ids = blip_model.generate(**inputs, max_length=50)
                    caption = blip_processor.decode(generated_ids[0], skip_special_tokens=True)
                    topic = caption.split()[0:3]  # Rough topic extraction
                cap.release()
        
        return content_score, {'topic': topic, 'word_count': word_count, 'density': density, 'diversity': diversity if 'diversity' in locals() else 0}
        
    except Exception as e:
        print(f"Content analysis error: {e}")
        return 50, {'topic': 'Analysis failed'}

def enhanced_analyze_relevance(transcript, content_details):
    """Analyze relevance to trends"""
    try:
        if not transcript:
            return 50, {'trend_score': 'Unknown'}
        
        # Improved trend detection: use sentence transformer for semantic similarity to known trends
        trending_topics = [
            "AI advancements in 2026", "climate change solutions", "cryptocurrency trends", "mental health awareness",
            "sustainable technology", "space exploration", "quantum computing", "remote work evolution"
        ]  # Updated with futuristic/2026-relevant trends
        
        matched = []
        relevance_score = 50
        model = get_sentence_transformer()
        if model:
            transcript_emb = model.encode(transcript)
            topic_embs = model.encode(trending_topics)
            similarities = np.inner(transcript_emb, topic_embs)
            max_sim = np.max(similarities)
            avg_sim = np.mean(similarities)
            relevance_score = min(100, (avg_sim * 80 + max_sim * 20) * 100)
            matched = [trending_topics[i] for i in range(len(trending_topics)) if similarities[i] > 0.4]
        else:
            # Fallback keyword matching
            for topic in trending_topics:
                if any(word.lower() in transcript.lower() for word in topic.split()):
                    matched.append(topic)
            relevance_score = 50 + len(matched) * 12
        
        trend_level = "High" if relevance_score > 80 else "Medium" if relevance_score > 60 else "Low"
        relevance_feedback = f"{'Highly' if trend_level == 'High' else 'Moderately' if trend_level == 'Medium' else 'Lowly'} relevant to current trends."
        
        recommendations = []
        if len(matched) < 2:
            recommendations.append(f"Incorporate trends like: {', '.join(trending_topics[:2])}")
        
        return relevance_score, {
            'trend_score': trend_level,
            'confidence': 0.85 if model else 0.6,
            'trending_matches': matched,
            'feedback': relevance_feedback,
            'recommendations': recommendations
        }
        
    except Exception as e:
        print(f"Relevance analysis error: {e}")
        return 60, {'trend_score': 'Medium', 'feedback': 'Basic relevance assumed', 'confidence': 0.5}

def detect_video_content_type(video_path, transcript=""):
    """
    Detect video content type using multi-signal approach:
      1. Zero-shot classification on transcript (highest accuracy)
      2. CLIP visual classification on sampled frames
      3. Audio-based heuristics
    Final result is a weighted combination for maximum accuracy.
    """
    content_types = ['singing', 'dancing', 'fighting', 'vlogging', 'music',
                     'educational', 'comedy', 'tutorial', 'interview', 'sports']
    scores = {ct: 0.0 for ct in content_types}
    method_used = []
    
    # ──── Signal 1: Zero-shot classification on transcript (most reliable) ────
    if transcript and len(transcript.strip()) > 30:
        classifier = get_zero_shot_classifier()
        if classifier:
            try:
                text_sample = transcript[:1024]
                zs_labels = [
                    "a person singing a song or performing vocals",
                    "people dancing or performing choreography",
                    "people fighting, martial arts, or physical combat",
                    "a person talking to the camera about their life, vlogging",
                    "music being played with instruments or a musical performance",
                    "educational content explaining concepts or teaching something",
                    "comedy, humor, jokes, or funny content",
                    "step by step tutorial or how-to instructions",
                    "an interview or conversation between people",
                    "sports, athletics, or physical competition"
                ]
                result = classifier(text_sample, candidate_labels=zs_labels, multi_label=True)
                zs_scores = dict(zip(result['labels'], result['scores']))
                
                for i, ct in enumerate(content_types):
                    scores[ct] += zs_scores.get(zs_labels[i], 0) * 0.55  # 55% weight
                
                method_used.append('zero-shot-transcript')
                print(f"  [ContentType] Zero-shot transcript analysis done")
            except Exception as e:
                print(f"  [ContentType] Zero-shot failed: {e}")
    
    # ──── Signal 2: CLIP visual classification on frames ────
    try:
        clip_model, clip_processor = get_clip_model()
        if clip_model and clip_processor:
            content_labels = [
                "A person singing or performing music on stage or in a studio",
                "People dancing or performing choreography to music",
                "People fighting, boxing, martial arts, or physical combat",
                "A person talking directly to the camera, vlogging, selfie style",
                "Musical instruments being played, band performing live music",
                "A classroom, whiteboard, slides, charts, or educational presentation",
                "Comedy sketch, funny reaction, prank, or humorous situation",
                "Step by step tutorial showing hands doing something, DIY, cooking, makeup",
                "Two or more people sitting and talking, interview setup",
                "Sports game, athletic performance, running, ball sports, gym workout"
            ]
            
            cap = cv2.VideoCapture(video_path)
            if cap.isOpened():
                frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                
                # Sample 8 frames for better coverage
                n_samples = min(8, max(3, frame_count // 30))
                frame_indices = [int(frame_count * (i + 0.5) / n_samples) for i in range(n_samples)]
                clip_scores = {ct: 0.0 for ct in content_types}
                frames_ok = 0
                
                for frame_idx in frame_indices:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
                    ret, frame = cap.read()
                    if not ret:
                        continue
                    try:
                        image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                        inputs = clip_processor(text=content_labels, images=image, return_tensors="pt", padding=True).to(get_device())
                        with torch.no_grad():
                            outputs = clip_model(**inputs)
                            probs = outputs.logits_per_image.softmax(dim=1)[0]
                        for i, ct in enumerate(content_types):
                            clip_scores[ct] += float(probs[i].cpu())
                        frames_ok += 1
                    except Exception as e:
                        print(f"  [ContentType] CLIP frame error: {e}")
                        continue
                
                cap.release()
                
                if frames_ok > 0:
                    clip_weight = 0.30 if method_used else 0.70  # More weight if no transcript
                    for ct in content_types:
                        scores[ct] += (clip_scores[ct] / frames_ok) * clip_weight
                    method_used.append('clip-visual')
                    print(f"  [ContentType] CLIP visual analysis done ({frames_ok} frames)")
    except Exception as e:
        print(f"  [ContentType] CLIP analysis error: {e}")
    
    # ──── Signal 3: Robust keyword heuristics (always runs) ────
    if transcript:
        transcript_lower = transcript.lower()
        words = transcript_lower.split()
        total_words = max(1, len(words))

        def _density(kw_list):
            hits = sum(1 for w in kw_list if w in transcript_lower)
            return hits / len(kw_list)

        # Music / singing indicators
        music_words = ['song', 'sing', 'singing', 'chorus', 'verse', 'melody', 'rhythm',
                       'beat', 'lyrics', 'album', 'track', 'music', 'vocal', 'band', 'guitar',
                       'piano', 'hook', 'rap', 'choir', 'notes', 'tune']
        singing_words = ['sing', 'singing', 'vocalist', 'voice', 'falsetto', 'harmonize',
                         'la la', 'oh oh', 'yeah yeah', 'chorus', 'verse', 'bridge']
        music_d = _density(music_words)
        singing_d = _density(singing_words)
        if music_d > 0.05:
            scores['music'] += music_d * 0.5
        if singing_d > 0.04:
            scores['singing'] += singing_d * 0.5

        # Educational indicators
        edu_words = ['learn', 'explain', 'understand', 'concept', 'lesson', 'knowledge',
                     'study', 'example', 'therefore', 'formula', 'equation', 'theory',
                     'definition', 'history', 'science', 'math', 'physics', 'biology',
                     'chemistry', 'economics', 'programming', 'algorithm', 'tutorial',
                     'lecture', 'course', 'topic', 'subject', 'teach', 'student']
        edu_d = _density(edu_words)
        if edu_d > 0.04:
            scores['educational'] += edu_d * 0.5
            scores['tutorial'] += edu_d * 0.2

        # Tutorial / how-to indicators
        tut_words = ['step', 'first', 'second', 'third', 'then', 'next', 'finally',
                     'how to', 'instructions', 'follow', 'apply', 'recipe', 'ingredients',
                     'install', 'setup', 'configure', 'diy', 'make', 'build', 'create',
                     'start by', 'begin with', 'you will need', 'required']
        tut_d = _density(tut_words)
        if tut_d > 0.05:
            scores['tutorial'] += tut_d * 0.5

        # Comedy indicators
        comedy_words = ['funny', 'joke', 'laugh', 'lol', 'haha', 'hilarious', 'prank',
                        'comedy', 'humor', 'skit', 'roast', 'meme', 'absurd', 'ridiculous',
                        'reaction', 'wtf', 'omg', 'crazy', 'weird', 'fail']
        comedy_d = _density(comedy_words)
        if comedy_d > 0.03:
            scores['comedy'] += comedy_d * 0.5

        # Vlog indicators
        vlog_words = ['today', 'my day', 'morning', 'routine', 'went to', 'bought',
                      'eating', 'travel', 'visited', 'woke up', 'got up', 'went out',
                      'haul', 'unboxing', 'try on', 'daily', 'week', 'life update',
                      "i'm", "we're", "i was", "i went", "i got", "i did"]
        vlog_d = _density(vlog_words)
        if vlog_d > 0.04:
            scores['vlogging'] += vlog_d * 0.4

        # Interview indicators
        interview_words = ['interview', 'question', 'answer', 'guest', 'host', 'tell me',
                           'so you', 'you said', 'your experience', 'podcast', 'talk show',
                           'what do you think', 'how did you', 'can you explain']
        interview_d = _density(interview_words)
        if interview_d > 0.03:
            scores['interview'] += interview_d * 0.4

        # Sports indicators
        sports_words = ['game', 'match', 'score', 'goal', 'player', 'team', 'win', 'lose',
                        'tournament', 'championship', 'sport', 'athlete', 'training',
                        'workout', 'exercise', 'gym', 'fitness', 'competition', 'race',
                        'kick', 'throw', 'catch', 'run', 'jump', 'fight', 'punch', 'kick']
        sports_d = _density(sports_words)
        if sports_d > 0.05:
            scores['sports'] += sports_d * 0.4
            scores['fighting'] += sports_d * 0.2

        method_used.append('keyword-heuristics')

    # ──── Signal 4: Basic visual heuristics (runs when no transcript + no CLIP) ────
    if not transcript and 'clip-visual' not in method_used:
        try:
            cap = cv2.VideoCapture(video_path)
            if cap.isOpened():
                fc = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                fps_v = cap.get(cv2.CAP_PROP_FPS) or 30
                dur_v = fc / fps_v

                motion_vals = []
                saturation_vals = []
                prev_gray_v = None
                n = min(20, max(5, fc // 30))
                step = max(1, fc // n)
                for idx in range(0, fc, step):
                    cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
                    ret, frame = cap.read()
                    if not ret:
                        continue
                    gray_v = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
                    saturation_vals.append(float(np.mean(hsv[:, :, 1])))
                    if prev_gray_v is not None:
                        motion_vals.append(float(np.mean(cv2.absdiff(gray_v, prev_gray_v))))
                    prev_gray_v = gray_v
                cap.release()

                avg_motion = float(np.mean(motion_vals)) if motion_vals else 0
                avg_sat = float(np.mean(saturation_vals)) if saturation_vals else 0

                # High motion + high saturation → sports/dancing/action
                if avg_motion > 15 and avg_sat > 80:
                    scores['sports'] += 0.25
                    scores['dancing'] += 0.20
                # High motion, lower saturation → educational screencast or tutorial
                elif avg_motion > 10 and avg_sat < 50:
                    scores['tutorial'] += 0.25
                    scores['educational'] += 0.20
                # Low motion, person-style (medium saturation) → vlogging/interview
                elif avg_motion < 5 and 40 < avg_sat < 120:
                    scores['vlogging'] += 0.25
                    scores['interview'] += 0.15
                # Low motion, very low saturation → screencast/educational
                elif avg_motion < 5:
                    scores['educational'] += 0.25
                    scores['tutorial'] += 0.20
                else:
                    scores['vlogging'] += 0.15  # safe default

                method_used.append('visual-heuristics')
                print(f"  [ContentType] Visual heuristics: motion={avg_motion:.1f}, sat={avg_sat:.1f}")
        except Exception as ve:
            print(f"  [ContentType] Visual heuristics error: {ve}")

    # ──── Determine final type ────
    if max(scores.values()) > 0:
        primary_type = max(scores.items(), key=lambda x: x[1])[0]
        confidence = scores[primary_type]
        # Normalize confidence to 0-1 range
        total = sum(scores.values())
        confidence = confidence / total if total > 0 else 0
        # Only fall back to 'unknown' if truly no signal
        if confidence < 0.12 and not method_used:
            primary_type = 'unknown'
    else:
        primary_type = 'unknown'
        confidence = 0.0
    
    print(f"  [ContentType] Final: {primary_type.upper()} (conf={confidence:.2%}) via {', '.join(method_used)}")
    
    return {
        'type': primary_type,
        'confidence': min(1.0, confidence),
        'indicators': {k: round(v, 4) for k, v in sorted(scores.items(), key=lambda x: x[1], reverse=True)}
    }

def enhanced_generate_feedback_simple(scores, audio_analysis, hook_details, 
                                     presentation_details, visual_details):
    """Generate feedback for hook, presentation, and visual edits only"""
    feedback = {}
    has_transcript = len(scores.get('transcript', '')) > 50
    
    # Hook feedback
    hook_score = scores.get('hook', 0)
    if hook_score >= 85:
        feedback['hook'] = "🎯 **Excellent Hook**: Captures attention instantly. Great job on visuals and opening narrative."
    elif hook_score >= 70:
        feedback['hook'] = "👍 **Strong Hook**: Effective start; consider adding more dynamic elements."
    elif hook_score >= 55:
        feedback['hook'] = "⚠ **Moderate Hook**: Functional but could use more curiosity or action in the first 5s."
    else:
        feedback['hook'] = "📉 **Weak Hook**: Risk of high bounce rate. Start with a question, fact, or visual surprise."
    
    # Presentation feedback
    presentation_score = scores.get('presentation', 0)
    if presentation_score >= 85:
        feedback['presentation'] = "🌟 **Outstanding Quality**: Crisp resolution, balanced lighting, stable shots, and good contrast."
    elif presentation_score >= 70:
        feedback['presentation'] = "📹 **Good Production**: Solid technically; check for minor lighting or stability issues."
    elif presentation_score >= 55:
        feedback['presentation'] = "⚙ **Adequate Quality**: Usable but improve contrast and stability for professionalism."
    else:
        feedback['presentation'] = "🔧 **Needs Improvement**: Address low resolution, poor lighting, or shaky camera."
    
    # Visual edits feedback
    visual_score = scores.get('visual_edits', 0)
    if visual_score >= 85:
        feedback['visual_edits'] = "🎬 **Dynamic Editing**: Perfect pacing keeps viewers engaged without overwhelming."
    elif visual_score >= 70:
        feedback['visual_edits'] = "✂️ **Good Pacing**: Effective rhythm; fine-tune cut frequency if needed."
    elif visual_score >= 55:
        feedback['visual_edits'] = "⏱️ **Moderate Pacing**: Add variety in edits to boost retention."
    else:
        feedback['visual_edits'] = "🐌 **Suboptimal Pacing**: Too slow or erratic; aim for 6-12 cuts/min."
    
    # Audio feedback
    has_audio = scores.get('has_audio', False)
    audio_quality = scores.get('audio_quality', 'Unknown')
    
    if has_audio:
        if audio_quality in ['Excellent', 'Good']:
            feedback['audio'] = f"🎧 **{audio_quality} Audio**: Clear with low noise ({scores.get('noise_level', 0):.1f}%)."
        elif audio_quality == 'Fair':
            feedback['audio'] = "🔈 **Fair Audio**: Understandable; reduce noise or boost clarity."
        else:
            feedback['audio'] = "🔇 **Poor Audio**: High noise or low clarity; use better recording equipment."
    else:
        feedback['audio'] = "🔇 **No Audio**: Add voiceover or music to boost engagement by up to 2x."
    
    # Overall summary (based on 3 main metrics)
    avg_score = (scores.get('hook', 0) + scores.get('presentation', 0) + scores.get('visual_edits', 0)) / 3
    
    if avg_score >= 85:
        overall = "🌟 **Outstanding Video**: Ready for upload with high success potential."
    elif avg_score >= 70:
        overall = "✅ **Strong Video**: Minor tweaks could push it to excellent."
    elif avg_score >= 55:
        overall = "📊 **Good Foundation**: Implement suggestions for better performance."
    else:
        overall = "🔧 **Requires Improvement**: Focus on low-scoring areas."
    
    feedback['overall'] = overall
    
    return feedback

def enhanced_generate_summary(scores, feedback, details):
    """Generate comprehensive AI summary with more detailed insights"""
    try:
        avg_score = sum([scores.get(k, 0) for k in ['hook', 'presentation', 'visual_edits']]) / 3
        
        summary_parts = []
        
        # Overall assessment
        if avg_score >= 85:
            summary_parts.append("## 🏆 **Outstanding Video Quality**")
            summary_parts.append("Professional-level production with strong viral indicators.")
        elif avg_score >= 70:
            summary_parts.append("## 👍 **Strong Performance**")
            summary_parts.append("Well-made with optimization opportunities.")
        elif avg_score >= 55:
            summary_parts.append("## 📊 **Good Foundation**")
            summary_parts.append("Solid start; refinements needed.")
        else:
            summary_parts.append("## 🎯 **Areas for Improvement**")
            summary_parts.append("Key enhancements can significantly boost quality.")
        
        summary_parts.append(f"\n**Overall Score: {avg_score:.1f}%**")
        summary_parts.append(f"**Duration: {scores.get('duration', 0):.1f} seconds**")
        summary_parts.append(f"**Audio: {'✅ Excellent/Good' if scores.get('audio_quality', '') in ['Excellent', 'Good'] else '⚠ Fair/Poor' if scores.get('has_audio', False) else '❌ None'}**")
        content_type = details.get('content_type', {}).get('type', 'unknown')
        summary_parts.append(f"**Content Type: {content_type.upper()}**")
        
        # Key strengths
        strengths = []
        for key, threshold in [('hook', 80), ('presentation', 80), ('visual_edits', 80)]:
            if scores.get(key, 0) >= threshold:
                strengths.append(f"{key.capitalize()} excellence")
        
        if strengths:
            summary_parts.append("\n### ✨ **Key Strengths:**")
            for strength in strengths:
                summary_parts.append(f"- {strength}")
        
        # Priority improvements
        improvements = []
        for key, threshold, suggestion in [
            ('hook', 65, "Enhance opening with action or questions"),
            ('presentation', 65, "Improve technical aspects like lighting/contrast"),
            ('visual_edits', 65, "Optimize pacing with more balanced cuts"),
        ]:
            if scores.get(key, 0) < threshold:
                improvements.append((key.capitalize(), suggestion))
        if not scores.get('has_audio', False):
            improvements.append(("Audio", "Add high-quality sound track"))
        
        if improvements:
            summary_parts.append("\n### 📈 **Priority Improvements:**")
            for area, suggestion in improvements[:4]:
                summary_parts.append(f"- **{area}**: {suggestion}")
        
        # Success prediction
        if avg_score >= 80:
            success_likelihood = "**High success potential** - Comparable to top-performing content."
        elif avg_score >= 65:
            success_likelihood = "**Good potential** - With tweaks, could achieve strong views/retention."
        else:
            success_likelihood = "**Moderate/Low potential** - Prioritize improvements for better results."
        
        summary_parts.append(f"\n### 🎯 **Success Prediction:**")
        summary_parts.append(success_likelihood)
        
        # Next steps
        summary_parts.append("\n### 🚀 **Recommended Next Steps:**")
        low_areas = [k for k in ['hook', 'presentation', 'visual_edits'] if scores.get(k, 0) < 70]
        for i, area in enumerate(low_areas[:3], 1):
            summary_parts.append(f"{i}. **Optimize {area.capitalize()}** - See feedback for details")
        
        summary_parts.append("\n---")
        summary_parts.append("*Enhanced AI analysis with improved accuracy models (2026 standards)*")
        
        return "\n".join(summary_parts)
        
    except Exception as e:
        print(f"Error generating enhanced summary: {e}")
        return "Analysis complete. Review scores and feedback for insights."

# MAIN ENHANCED ANALYSIS FUNCTION
def analyze_video_with_ai(video_path, video_url=None):
    """
    Complete video analysis pipeline with HuggingFace virality prediction.
    Extracts audio, transcribes, detects language, analyzes video quality,
    and predicts virality using zero-shot classification + calibrated scoring.
    """
    try:
        print("=" * 80)
        print("ENHANCED VIDEO ANALYSIS WITH ML VIRALITY PREDICTION")
        print("=" * 80)
        
        # Step 1: Extract video metadata
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise Exception("Could not open video file")
        
        fps = cap.get(cv2.CAP_PROP_FPS)
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        duration = frame_count / fps if fps > 0 else 0
        cap.release()
        
        print(f"[META] Duration: {duration:.1f}s | FPS: {fps:.1f} | Resolution: {width}x{height}")
        
        # Step 2: Extract audio and transcribe (Whisper)
        print("\n[1/6] Extracting audio and transcribing with Whisper...")
        audio_analysis = enhanced_analyze_audio(video_path)
        has_audio = audio_analysis['has_audio']
        transcript = audio_analysis.get('transcript', '')
        audio_quality_label = audio_analysis.get('audio_quality', 'Unknown')
        clarity_score = audio_analysis.get('clarity_score', 0)
        noise_level = audio_analysis.get('noise_level', 0)
        
        if has_audio:
            print(f"  Audio: {audio_quality_label} | Clarity: {clarity_score:.1f} | Noise: {noise_level:.1f}%")
            if transcript:
                print(f"  Transcript: {len(transcript)} chars extracted")
            else:
                print("  No speech detected in audio")
        else:
            print("  No audio track detected")
        
        # Step 3: Detect language from transcript
        print("\n[2/6] Detecting language...")
        language = detect_transcript_language(transcript) if transcript else 'unknown'
        print(f"  Language: {language}")
        
        # Step 4: Analyze visual components
        print("\n[3/6] Analyzing hook (first 5-10 seconds)...")
        hook_score, hook_details = enhanced_analyze_hook(video_path, transcript, fps, frame_count)
        print(f"  Hook: {hook_score:.1f}% - {hook_details.get('verdict', '')}")
        
        print("\n[4/6] Analyzing presentation quality...")
        presentation_score, presentation_details = enhanced_analyze_presentation(video_path, fps, frame_count)
        print(f"  Presentation: {presentation_score:.1f}% - {presentation_details.get('summary', '')}")
        
        print("\n[5/6] Analyzing visual edits and pacing...")
        visual_score, visual_details = enhanced_analyze_visual_edits(video_path, fps, frame_count)
        print(f"  Pacing: {visual_score:.1f}% - {visual_details.get('pace', '')} ({visual_details.get('edits_per_minute', 0):.1f}/min)")
        
        # Step 5: Detect content type
        content_type_analysis = detect_video_content_type(video_path, transcript)
        content_type = content_type_analysis.get('type', 'unknown')
        content_type_confidence = content_type_analysis.get('confidence', 0)
        youtube_category = map_to_youtube_category(content_type, transcript)
        print(f"  Content Type: {content_type.upper()} ({content_type_confidence:.0%}) -> YouTube: {youtube_category}")
        
        # Step 6: ML Virality Prediction (HuggingFace)
        print("\n[6/6] Running HuggingFace ML virality prediction...")
        virality_input = {
            'transcript': transcript,
            'duration': duration,
            'width': width,
            'height': height,
            'fps': fps,
            'has_audio': has_audio,
            'audio_clarity': clarity_score,
            'noise_level': noise_level,
            'hook_score': hook_score,
            'presentation_score': presentation_score,
            'pacing_score': visual_score,
            'content_type': content_type,
            'language': language
        }
        
        virality_score, feature_scores = predict_virality(virality_input)
        print(f"\n  === VIRALITY SCORE: {virality_score}/100 ===")
        for feat, val in feature_scores.items():
            if feat not in ('type_bonus', 'lang_bonus'):
                print(f"    {feat}: {val}")
        
        # Step 7: Generate smart recommendations
        recommendation_metadata = {**virality_input, 'presentation_score': presentation_score}
        recommendations = generate_smart_recommendations(feature_scores, recommendation_metadata)
        print(f"\n  Generated {len(recommendations)} recommendations")
        
        # Step 8: Generate feedback text
        final_scores = {
            'hook': hook_score,
            'presentation': presentation_score,
            'visual_edits': visual_score,
            'has_audio': has_audio,
            'duration': duration,
            'transcript': transcript,
            'audio_quality': audio_quality_label,
            'noise_level': noise_level
        }
        
        feedback = enhanced_generate_feedback_simple(final_scores, audio_analysis, hook_details,
                                                     presentation_details, visual_details)
        
        ai_summary = enhanced_generate_summary(final_scores, feedback, {
            'hook': hook_details,
            'presentation': presentation_details,
            'visual_edits': visual_details,
            'audio': audio_analysis,
            'content_type': content_type_analysis
        })
        
        print(f"\n{'=' * 80}")
        print(f"ANALYSIS COMPLETE | Virality: {virality_score}% | Type: {content_type.upper()} | Lang: {language}")
        print(f"{'=' * 80}")
        
        return {
            # Core virality score
            'virality_score': virality_score,
            'feature_scores': feature_scores,
            
            # Individual scores
            'hook': hook_score,
            'presentation': presentation_score,
            'visual_edits': visual_score,
            
            # Feature breakdown
            'engagement_score': feature_scores.get('engagement', 0),
            'sentiment_score': feature_scores.get('sentiment', 0),
            'audio_score': feature_scores.get('audio', 0),
            'video_quality_score': feature_scores.get('video_quality', 0),
            'duration_score': feature_scores.get('duration', 0),
            'pacing_score': feature_scores.get('pacing', 0),
            
            # Metadata
            'content_type': content_type,
            'content_type_confidence': content_type_confidence,
            'content_type_indicators': content_type_analysis.get('indicators', {}),
            'youtube_category': youtube_category,
            'duration': duration,
            'width': width,
            'height': height,
            'fps': fps,
            'language': language,
            
            # Audio & Transcript
            'has_audio': has_audio,
            'audio_quality': audio_quality_label,
            'transcript': transcript,
            
            # Feedback & Recommendations
            'feedback': feedback,
            'ai_summary': ai_summary,
            'recommendations': recommendations,
        }
        
    except Exception as e:
        print(f"\n{'!' * 80}")
        print(f"ERROR in video analysis: {str(e)}")
        import traceback
        traceback.print_exc()
        print(f"{'!' * 80}")
        
        return {
            'virality_score': 45,
            'feature_scores': {},
            'hook': 50, 'presentation': 50, 'visual_edits': 50,
            'engagement_score': 40, 'sentiment_score': 50,
            'audio_score': 30, 'video_quality_score': 50,
            'duration_score': 50, 'pacing_score': 50,
            'content_type': 'unknown', 'content_type_confidence': 0,
            'content_type_indicators': {},
            'youtube_category': 'Entertainment',
            'duration': 0, 'width': 0, 'height': 0, 'fps': 0,
            'language': 'unknown',
            'has_audio': False, 'audio_quality': 'Unknown',
            'transcript': '',
            'feedback': {
                'overall': 'Analysis encountered an error. The scores shown are approximate.',
                'hook': 'Could not fully analyze video hook.',
                'audio': 'Audio analysis incomplete.'
            },
            'ai_summary': 'Analysis completed with limited accuracy due to an error. Please try uploading again.',
            'recommendations': [
                {'category': 'System', 'icon': '\u26a0\ufe0f', 'priority': 'high',
                 'title': 'Re-upload Video', 'detail': 'Analysis encountered an error.',
                 'action': 'Try uploading the video again. Ensure it is MP4 format and under 500MB.'}
            ]
        }

# UPLOAD VIDEO VIEW
def _get_gemini_score(title, description, language, duration_str, thumbnail_file):
    """Call Gemini API and return (score, reason) or (None, None) on failure."""
    import urllib.request
    import urllib.error
    import base64
    from django.conf import settings as django_settings

    GEMINI_API_KEY = getattr(django_settings, 'GEMINI_API_KEY', '')
    if not GEMINI_API_KEY or not title:
        return None, None

    prompt_text = (
        "You are an expert YouTube algorithm analyst with deep knowledge of viral content patterns.\n\n"
        "Predict the virality score (0-100) for a YouTube video based on the metadata below.\n\n"
        "Scoring guide:\n"
        "  0-25 : Very low — niche or poor title, unappealing content\n"
        "  26-50: Below average — some appeal but missing key virality factors\n"
        "  51-70: Average to good — decent engagement potential\n"
        "  71-85: High viral potential — strong title, optimal length, broad appeal\n"
        "  86-100: Potential viral hit — exceptional title, perfect format, massive appeal\n\n"
        f"Title      : {title}\n"
        f"Description: {description if description else 'Not provided'}\n"
        f"Duration   : {duration_str}\n"
        f"Language   : {language}\n"
        f"Thumbnail  : {'Provided — judge its visual appeal from the attached image' if thumbnail_file else 'Not provided'}\n\n"
        "Key factors to weigh: title click-through potential, emotional trigger words, keyword strength, "
        "description quality and SEO, optimal video length for format, language audience size, "
        "thumbnail contrast and curiosity gap.\n\n"
        "Respond ONLY with valid JSON (no markdown, no extra text):\n"
        '{"virality_score": <integer 0-100>, "reason": "<one concise sentence, max 18 words>"}'
    )

    parts = [{"text": prompt_text}]

    if thumbnail_file:
        try:
            thumb_bytes = thumbnail_file.read()
            thumb_b64 = base64.b64encode(thumb_bytes).decode('utf-8')
            mime_type = thumbnail_file.content_type or 'image/jpeg'
            parts.insert(0, {"inline_data": {"mime_type": mime_type, "data": thumb_b64}})
        except Exception:
            pass

    payload = json.dumps({
        "contents": [{"parts": parts}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 150},
    }).encode('utf-8')

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.5-flash-lite:generateContent?key={GEMINI_API_KEY}"
    )

    try:
        req = urllib.request.Request(
            url, data=payload,
            headers={'Content-Type': 'application/json'},
            method='POST'
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            result = json.loads(resp.read().decode('utf-8'))
        raw = result['candidates'][0]['content']['parts'][0]['text'].strip()
        json_match = re.search(r'\{[^{}]+\}', raw, re.DOTALL)
        if not json_match:
            return None, None
        prediction = json.loads(json_match.group())
        score = max(0, min(100, int(round(float(prediction.get('virality_score', 50))))))
        reason = str(prediction.get('reason', ''))[:220]
        print(f"  [Gemini score] {score} — {reason}")
        return score, reason
    except Exception as e:
        print(f"  [Gemini score] Failed: {e}")
        return None, None


def upload_video(request):
    """Handle video upload and full ML analysis pipeline"""
    if request.method == 'POST':
        video = request.FILES.get('video')
        if not video:
            return JsonResponse({'success': False, 'error': 'No video provided'}, status=400)
        
        # Save video temporarily
        temp_dir = 'temp_videos'
        os.makedirs(temp_dir, exist_ok=True)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        video_path = os.path.join(temp_dir, f'upload_{timestamp}.mp4')
        
        with open(video_path, 'wb+') as f:
            for chunk in video.chunks():
                f.write(chunk)
        
        try:
            # Run full ML analysis pipeline
            results = analyze_video_with_ai(video_path)
            
            # The virality score from the ML model
            ml_virality_score = results.get('virality_score', 0)

            # Get Gemini score from text fields submitted alongside the video
            title = request.POST.get('title', '').strip()
            description = request.POST.get('description', '').strip()
            language = request.POST.get('language', 'English').strip()
            try:
                total_secs = int(request.POST.get('length', '0') or '0')
                dur_mins = total_secs // 60
                dur_secs = total_secs % 60
                duration_str = f"{dur_mins}m {dur_secs}s" if total_secs > 0 else "Not specified"
            except (ValueError, TypeError):
                duration_str = "Not specified"
            thumbnail = request.FILES.get('thumbnail')

            gemini_score, gemini_reason = None, None
            if title:
                gemini_score, gemini_reason = _get_gemini_score(title, description, language, duration_str, thumbnail)

            if gemini_score is not None:
                virality_score = round((ml_virality_score + gemini_score) / 2, 1)
                print(f"  [Combined score] ML={ml_virality_score}, Gemini={gemini_score}, Avg={virality_score}")
            else:
                virality_score = ml_virality_score

            # Save to database with all fields
            try:
                video_analysis = VideoAnalysis.objects.create(
                    user=request.user,
                    # Core scores
                    hook_score=results.get('hook', 0),
                    presentation_score=results.get('presentation', 0),
                    visual_edits_score=results.get('visual_edits', 0),
                    success_rate=virality_score,
                    
                    # Video metadata
                    duration=results.get('duration', 0),
                    video_resolution=f"{results.get('width', 0)}x{results.get('height', 0)}",
                    video_fps=results.get('fps', 0),
                    
                    # Audio & Transcript
                    has_audio=results.get('has_audio', False),
                    audio_quality=results.get('audio_quality', 'Unknown'),
                    transcript=results.get('transcript', ''),
                    language=results.get('language', 'unknown'),
                    
                    # Content classification
                    content_type=results.get('content_type', 'unknown'),
                    content_type_confidence=results.get('content_type_confidence', 0),
                    youtube_category=results.get('youtube_category', 'Entertainment'),
                    
                    # Feature breakdown scores
                    engagement_score=results.get('engagement_score', 0),
                    sentiment_score=results.get('sentiment_score', 0),
                    audio_score=results.get('audio_score', 0),
                    video_quality_score=results.get('video_quality_score', 0),
                    duration_score=results.get('duration_score', 0),
                    pacing_score=results.get('pacing_score', 0),
                    
                    # Detailed data as JSON
                    results_json={
                        'feature_scores': results.get('feature_scores', {}),
                        'feedback': results.get('feedback', {}),
                        'content_type_indicators': results.get('content_type_indicators', {}),
                        'ml_virality_score': ml_virality_score,
                        'gemini_score': gemini_score,
                        'gemini_reason': gemini_reason,
                    },
                    ai_summary=results.get('ai_summary', ''),
                    recommendations=results.get('recommendations', []),
                )
                
                analysis_id = video_analysis.id
            except Exception as e:
                print(f"Database save error: {e}")
                import traceback
                traceback.print_exc()
                analysis_id = None
            
            # JSON response for AJAX
            response_data = {
                'success': True,
                'analysis_id': analysis_id,
                'virality_score': virality_score,
            }
            
            return JsonResponse(response_data)
        
        except Exception as e:
            print(f"Analysis error: {e}")
            import traceback
            traceback.print_exc()
            return JsonResponse({'success': False, 'error': 'Analysis failed. Please try again.'}, status=500)
        
        finally:
            if os.path.exists(video_path):
                os.remove(video_path)
    
    return render(request, 'upload.html')

# NEW API FOR TRANSCRIPT
@csrf_exempt
@login_required
@require_http_methods(["POST"])
def transcript_api(request):
    """API to extract transcript from video"""
    video = request.FILES.get('video')
    if not video:
        return JsonResponse({'success': False, 'error': 'No video provided'}, status=400)
    
    temp_dir = 'temp_videos'
    os.makedirs(temp_dir, exist_ok=True)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    video_path = os.path.join(temp_dir, f'transcript_{timestamp}.mp4')
    
    with open(video_path, 'wb+') as f:
        for chunk in video.chunks():
            f.write(chunk)
    
    try:
        audio_analysis = enhanced_analyze_audio(video_path)
        transcript = audio_analysis.get('transcript', '')
        return JsonResponse({'success': True, 'transcript': transcript})
    except Exception as e:
        print(f"Transcript error: {e}")
        return JsonResponse({'success': False, 'error': 'Transcript extraction failed'}, status=500)
    finally:
        if os.path.exists(video_path):
            os.remove(video_path)

# NEW API FOR RELEVANCE
@csrf_exempt
@login_required
@require_http_methods(["POST"])
def relevance_api(request):
    """API to analyze relevance, requires transcript or video"""
    transcript = request.POST.get('transcript', '')
    video = request.FILES.get('video')
    
    if not transcript and not video:
        return JsonResponse({'success': False, 'error': 'Provide either transcript or video'}, status=400)
    
    if video:
        temp_dir = 'temp_videos'
        os.makedirs(temp_dir, exist_ok=True)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        video_path = os.path.join(temp_dir, f'relevance_{timestamp}.mp4')
        
        with open(video_path, 'wb+') as f:
            for chunk in video.chunks():
                f.write(chunk)
        
        try:
            audio_analysis = enhanced_analyze_audio(video_path)
            transcript = audio_analysis.get('transcript', '')
        except Exception as e:
            print(f"Relevance audio error: {e}")
            return JsonResponse({'success': False, 'error': 'Audio extraction failed'}, status=500)
        finally:
            if os.path.exists(video_path):
                os.remove(video_path)
    
    if not transcript:
        return JsonResponse({'success': False, 'error': 'No transcript available'}, status=400)
    
    try:
        content_details = {}  # Placeholder, can enhance if needed
        relevance_score, relevance_details = enhanced_analyze_relevance(transcript, content_details)
        return JsonResponse({'success': True, 'relevance_score': relevance_score, 'details': relevance_details})
    except Exception as e:
        print(f"Relevance error: {e}")
        return JsonResponse({'success': False, 'error': 'Relevance analysis failed'}, status=500)

# NEW API FOR COMPLETE TRANSCRIPT PROCESSING
@csrf_exempt
@login_required
@require_http_methods(["POST"])
def transcript_processing_api(request):
    """Complete transcript processing: Extract, Detect Language, Translate, Analyze, Feedback"""
    video = request.FILES.get('video')
    
    if not video:
        return JsonResponse({
            'success': False,
            'error': 'No video file provided'
        }, status=400)
    
    temp_dir = 'temp_videos'
    os.makedirs(temp_dir, exist_ok=True)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    video_path = os.path.join(temp_dir, f'transcript_process_{timestamp}.mp4')
    
    with open(video_path, 'wb+') as f:
        for chunk in video.chunks():
            f.write(chunk)
    
    try:
        # Step 1: Extract transcript from video
        print("[1/3] Extracting transcript...")
        audio_analysis = enhanced_analyze_audio(video_path)
        transcript = audio_analysis.get('transcript', '')
        audio_quality = audio_analysis.get('audio_quality', 'Unknown')
        has_audio = audio_analysis.get('has_audio', False)
        
        if not transcript or len(transcript) < 10:
            return JsonResponse({
                'success': False,
                'error': 'Unable to extract transcript from video',
                'has_audio': has_audio,
                'audio_quality': audio_quality
            }, status=400)
        
        print(f"✓ Transcript extracted: {len(transcript)} characters")
        
        # Step 2: Detect language (simple implementation)
        print("[2/3] Analyzing transcript...")
        language = 'English'  # Default
        try:
            import langdetect
            language = langdetect.detect(transcript)
            lang_name = langdetect.detect_langs(transcript)[0]
            print(f"✓ Language detected: {language} (confidence: {lang_name.prob:.2f})")
        except:
            print("⚠ Using default language: English")
        
        # Step 3: Analyze transcript quality
        word_count = len(transcript.split())
        sentence_count = len(re.split(r'[.!?]+', transcript))
        avg_word_per_sentence = word_count / sentence_count if sentence_count > 0 else 0
        
        # Analyze semantic quality
        semantic_quality = 'Good'
        if avg_word_per_sentence < 5:
            semantic_quality = 'Poor - Sentences too short'
        elif avg_word_per_sentence > 30:
            semantic_quality = 'Fair - Sentences too long'
        else:
            semantic_quality = 'Good - Well-structured'
        
        # Sentiment/Tone analysis (basic)
        tone_analysis = 'Neutral'
        try:
            positive_words = ['great', 'excellent', 'amazing', 'wonderful', 'fantastic', 'good', 'love', 'awesome']
            negative_words = ['bad', 'terrible', 'awful', 'horrible', 'hate', 'worst', 'poor', 'disappointing']
            
            transcript_lower = transcript.lower()
            pos_count = sum(1 for word in positive_words if word in transcript_lower)
            neg_count = sum(1 for word in negative_words if word in transcript_lower)
            
            if pos_count > neg_count:
                tone_analysis = 'Positive'
            elif neg_count > pos_count:
                tone_analysis = 'Negative'
            else:
                tone_analysis = 'Neutral'
        except:
            pass
        
        # Step 4: Generate comprehensive feedback
        transcript_feedback = {
            'length_words': word_count,
            'sentence_count': sentence_count,
            'avg_words_per_sentence': round(avg_word_per_sentence, 2),
            'structure_quality': semantic_quality,
            'tone': tone_analysis,
            'recommendations': []
        }
        
        # Recommendations based on analysis
        if word_count < 100:
            transcript_feedback['recommendations'].append('Expand transcript - more content needed for better analysis')
        if avg_word_per_sentence > 20:
            transcript_feedback['recommendations'].append('Break up long sentences for better clarity')
        if avg_word_per_sentence < 5:
            transcript_feedback['recommendations'].append('Expand sentences - too fragmented')
        if tone_analysis == 'Negative':
            transcript_feedback['recommendations'].append('Consider more positive language for better engagement')
        
        if not transcript_feedback['recommendations']:
            transcript_feedback['recommendations'].append('Transcript quality is good - ready for publishing')
        
        # Step 5: Compile results
        print("[3/3] Compiling results...")
        
        response_data = {
            'success': True,
            'transcript': transcript,
            'language': language,
            'audio_quality': audio_quality,
            'has_audio': has_audio,
            'analysis': {
                'word_count': word_count,
                'sentence_count': sentence_count,
                'avg_words_per_sentence': round(avg_word_per_sentence, 2),
                'structure_quality': semantic_quality,
                'tone': tone_analysis,
                'character_count': len(transcript)
            },
            'feedback': transcript_feedback,
            'processing_timestamp': timestamp
        }
        
        print("✓ Transcript processing complete")
        return JsonResponse(response_data)
        
    except Exception as e:
        print(f"❌ Transcript processing error: {e}")
        import traceback
        traceback.print_exc()
        return JsonResponse({
            'success': False,
            'error': f'Transcript processing failed: {str(e)}'
        }, status=500)
    
    finally:
        if os.path.exists(video_path):
            os.remove(video_path)

# ADDITIONAL API ENDPOINTS FOR TRANSCRIPT PROCESSING

@csrf_exempt
@login_required
@require_http_methods(["POST"])
def detect_language_api(request):
    """Detect language from transcript"""
    transcript = request.POST.get('transcript', '')
    
    if not transcript:
        return JsonResponse({
            'success': False,
            'error': 'No transcript provided'
        }, status=400)
    
    try:
        language = 'English'
        confidence = 0.9
        
        try:
            import langdetect
            language = langdetect.detect(transcript)
            lang_info = langdetect.detect_langs(transcript)[0]
            confidence = lang_info.prob
        except:
            pass
        
        return JsonResponse({
            'success': True,
            'language': language,
            'confidence': confidence
        })
    
    except Exception as e:
        print(f"Language detection error: {e}")
        return JsonResponse({
            'success': False,
            'error': 'Language detection failed'
        }, status=500)

@csrf_exempt
@login_required
@require_http_methods(["POST"])
def translate_transcript_api(request):
    """Translate transcript to target language"""
    transcript = request.POST.get('transcript', '')
    target_language = request.POST.get('target_language', 'English')
    
    if not transcript:
        return JsonResponse({
            'success': False,
            'error': 'No transcript provided'
        }, status=400)
    
    try:
        # Basic fallback - in production, use Google Translate or similar API
        translated = transcript  # Placeholder
        
        try:
            from google.cloud import translate_v2
            # Would require Google Cloud setup
            # translated = translate_client.translate_text(transcript, target_language)
        except:
            pass
        
        return JsonResponse({
            'success': True,
            'original': transcript,
            'translated': translated,
            'target_language': target_language,
            'note': 'Translation API requires external service setup'
        })
    
    except Exception as e:
        print(f"Translation error: {e}")
        return JsonResponse({
            'success': False,
            'error': 'Translation failed'
        }, status=500)

@csrf_exempt
@login_required
@require_http_methods(["POST"])
def analyze_content_api(request):
    """Analyze content quality from transcript"""
    transcript = request.POST.get('transcript', '')
    video = request.FILES.get('video')
    
    if not transcript and not video:
        return JsonResponse({
            'success': False,
            'error': 'Provide either transcript or video'
        }, status=400)
    
    try:
        # Extract transcript from video if provided
        if video and not transcript:
            temp_dir = 'temp_videos'
            os.makedirs(temp_dir, exist_ok=True)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            video_path = os.path.join(temp_dir, f'content_analyze_{timestamp}.mp4')
            
            with open(video_path, 'wb+') as f:
                for chunk in video.chunks():
                    f.write(chunk)
            
            try:
                audio_analysis = enhanced_analyze_audio(video_path)
                transcript = audio_analysis.get('transcript', '')
            finally:
                if os.path.exists(video_path):
                    os.remove(video_path)
        
        if not transcript:
            return JsonResponse({
                'success': False,
                'error': 'Unable to extract transcript'
            }, status=400)
        
        # Analyze content
        word_count = len(transcript.split())
        sentence_count = len(re.split(r'[.!?]+', transcript))
        unique_words = len(set(transcript.lower().split()))
        avg_word_length = sum(len(word) for word in transcript.split()) / word_count if word_count > 0 else 0
        
        # Calculate content quality score
        vocabulary_diversity = (unique_words / word_count * 100) if word_count > 0 else 0
        content_quality = min(100, (vocabulary_diversity * 0.5 + (word_count / 100) * 0.5))
        
        # Identify main topics (simple keyword extraction)
        stop_words = {'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'is', 'are', 'was', 'were', 'be', 'been'}
        words = [w.lower() for w in transcript.split() if w.lower() not in stop_words and len(w) > 3]
        word_freq = {}
        for word in words:
            word_freq[word] = word_freq.get(word, 0) + 1
        
        top_topics = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)[:5]
        
        return JsonResponse({
            'success': True,
            'analysis': {
                'word_count': word_count,
                'sentence_count': sentence_count,
                'unique_words': unique_words,
                'vocabulary_diversity': round(vocabulary_diversity, 2),
                'avg_word_length': round(avg_word_length, 2),
                'content_quality_score': round(content_quality, 2),
                'top_topics': [{'word': w[0], 'frequency': w[1]} for w in top_topics]
            }
        })
    
    except Exception as e:
        print(f"Content analysis error: {e}")
        return JsonResponse({
            'success': False,
            'error': 'Content analysis failed'
        }, status=500)

@login_required
def video_analysis_history(request):
    """Display user's video analysis history"""
    try:
        analyses = VideoAnalysis.objects.filter(user=request.user).order_by('-uploaded_at')[:20]
        
        history_data = []
        for analysis in analyses:
            history_data.append({
                'id': analysis.id,
                'created_at': analysis.uploaded_at.isoformat() if analysis.uploaded_at else '',
                'duration': analysis.duration,
                'scores': {
                    'hook': analysis.hook_score,
                    'presentation': analysis.presentation_score,
                    'visual_edits': analysis.visual_edits_score
                },
                'virality_score': analysis.success_rate,
                'content_type': analysis.content_type or 'unknown',
                'ai_summary': (analysis.ai_summary[:200] + '...') if analysis.ai_summary else 'No summary'
            })
        
        return render(request, 'analysis_history.html', {
            'analyses': history_data,
            'total_analyses': VideoAnalysis.objects.filter(user=request.user).count()
        })
    
    except Exception as e:
        print(f"History retrieval error: {e}")
        import traceback
        traceback.print_exc()
        return render(request, 'analysis_history.html', {'analyses': [], 'error': 'Could not retrieve history'})

@login_required
def video_analysis_detail(request, analysis_id):
    """Display detailed analysis results with ML predictions"""
    try:
        analysis = VideoAnalysis.objects.get(id=analysis_id, user=request.user)
        
        # Parse stored JSON data
        results_data = analysis.results_json if isinstance(analysis.results_json, dict) else {}
        feedback = results_data.get('feedback', {})
        feature_scores = results_data.get('feature_scores', {})
        
        # Build content type indicators for template
        indicators_raw = results_data.get('content_type_indicators', {})
        content_type_indicators = [
            {'type': k, 'score': round(v * 100, 1)}
            for k, v in sorted(indicators_raw.items(), key=lambda x: x[1], reverse=True)
        ] if indicators_raw else []
        
        # Build recommendations list
        recommendations = analysis.recommendations if isinstance(analysis.recommendations, list) else []
        
        context = {
            'analysis': analysis,
            'feedback': feedback,
            'feature_scores': feature_scores,
            'content_type_indicators': content_type_indicators,
            'recommendations': recommendations,
        }
        
        return render(request, 'analysis_detail.html', context)
    
    except VideoAnalysis.DoesNotExist:
        return render(request, 'analysis_detail.html', {'error': 'Analysis not found'}, status=404)
    except Exception as e:
        print(f"Detail retrieval error: {e}")
        import traceback
        traceback.print_exc()
        return render(request, 'analysis_detail.html', {'error': 'Could not retrieve analysis'}, status=500)

@csrf_exempt
@require_http_methods(["GET"])
def test_video_analysis_demo(request):
    """Demo endpoint returning sample analysis data"""
    try:
        demo_response = {
            'success': True,
            'message': 'Demo video analysis endpoint working',
            'sample_analysis': {
                'hook': 82.5,
                'presentation': 88.3,
                'visual_edits': 85.1,
                'content_type': 'tutorial',
                'content_type_confidence': 0.92,
                'audio_quality': 'Excellent',
                'has_audio': True,
                'feedback': {
                    'hook': '🎯 **Excellent Hook**: Captures attention instantly. Great job on visuals and opening narrative.',
                    'presentation': '🌟 **Outstanding Quality**: Crisp resolution, balanced lighting, stable shots, and good contrast.',
                    'visual_edits': '🎬 **Dynamic Editing**: Perfect pacing keeps viewers engaged without overwhelming.',
                    'audio': '🎧 **Excellent Audio**: Clear with low noise (12.5%).',
                    'overall': '🌟 **Outstanding Video**: Ready for upload with high success potential.'
                },
                'ai_summary': '## 🏆 **Outstanding Video Quality**\nProfessional-level production with strong viral indicators.\n\n**Overall Score: 85.3%**',
                'estimated_success_rate': 85.3
            },
            'endpoints': {
                'upload': '/upload/',
                'transcript': '/api/transcript/',
                'process_transcript': '/api/transcript/process/',
                'detect_language': '/api/transcript/detect-language/',
                'analyze_content': '/api/transcript/analyze/',
                'history': '/analysis-history/',
                'relevance': '/api/relevance/'
            }
        }
        
        return JsonResponse(demo_response)
    
    except Exception as e:
        print(f"Demo error: {e}")
        return JsonResponse({
            'success': False,
            'error': 'Demo endpoint error'
        }, status=500)

# Pre-load lightweight models on startup (skip during management commands like migrate/makemigrations)
import sys
_is_management_command = any(cmd in sys.argv for cmd in ['makemigrations', 'migrate', 'collectstatic', 'shell', 'test'])
if not _is_management_command:
    try:
        get_device()
        get_clip_model()
        # Heavy models (zero-shot, sentiment, BLIP, Whisper) are loaded lazily on first use
        # to avoid slow server startup and version-compatibility errors.
    except Exception as e:
        print(f"Error pre-loading models: {e}")