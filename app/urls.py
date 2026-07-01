from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('signup/', views.signup, name='signup'),
    path('login/', views.login_page, name='login'),
    path('api/signup/', views.signup_ajax, name='signup_ajax'),
    path('api/login/', views.login_ajax, name='login_ajax'),
    path('logout/', views.logout_view, name='logout'),
    path('upload/', views.upload_video, name='upload_video'),
    path('api/gemini-predict/', views.gemini_virality_predict, name='gemini_predict'),
    
    # Transcript Processing APIs
    path('api/transcript/', views.transcript_api, name='transcript_api'),
    path('api/transcript/process/', views.transcript_processing_api, name='transcript_processing_api'),
    path('api/transcript/detect-language/', views.detect_language_api, name='detect_language_api'),
    path('api/transcript/translate/', views.translate_transcript_api, name='translate_transcript_api'),
    path('api/transcript/analyze/', views.analyze_content_api, name='analyze_content_api'),
    
    # Other Analysis APIs
    path('api/relevance/', views.relevance_api, name='relevance_api'),
    
    # Video Analysis History and Detail Views
    path('analysis-history/', views.video_analysis_history, name='analysis_history'),
    path('analysis/<int:analysis_id>/', views.video_analysis_detail, name='analysis_detail'),
    
    # Demo and Test
    path('api/demo/', views.test_video_analysis_demo, name='test_demo'),
]
