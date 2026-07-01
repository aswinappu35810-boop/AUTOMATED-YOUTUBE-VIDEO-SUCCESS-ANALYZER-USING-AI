from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver

# Create your models here.

class Profile(models.Model):
    """User profile model to store additional user details"""
    
 
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
  
    phone_number = models.CharField(max_length=15, blank=True, null=True)
    
    videos_analyzed = models.IntegerField(default=0)
    total_views = models.IntegerField(default=0)
    average_rating = models.FloatField(default=0.0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    
    def __str__(self):
        return f"{self.user.username}'s Profile"
    
    class Meta:
        verbose_name = "User Profile"
        verbose_name_plural = "User Profiles"
        ordering = ['-created_at']


# Signal to create Profile when User is created
@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.create(user=instance)

# Signal to save Profile when User is saved
@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    instance.profile.save()

from django.db import models

class VideoAnalysis(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='video_analyses')
    video = models.FileField(upload_to='videos/', blank=True, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    
    # Core scores (0-100)
    hook_score = models.FloatField(default=0)
    presentation_score = models.FloatField(default=0)
    visual_edits_score = models.FloatField(default=0)
    content_score = models.FloatField(default=0)
    relevance_score = models.FloatField(default=0)
    success_rate = models.FloatField(default=0)  # Overall virality score 0-100
    
    # Video metadata
    duration = models.FloatField(default=0)
    video_resolution = models.CharField(max_length=20, blank=True, default='')
    video_fps = models.FloatField(default=0)
    
    # Audio & Transcript
    has_audio = models.BooleanField(default=False)
    audio_quality = models.CharField(max_length=20, blank=True, default='Unknown')
    transcript = models.TextField(blank=True, default='')
    language = models.CharField(max_length=50, blank=True, default='unknown')
    
    # Content classification
    content_type = models.CharField(max_length=50, blank=True, default='unknown')
    content_type_confidence = models.FloatField(default=0)
    youtube_category = models.CharField(max_length=100, blank=True, default='')
    
    # Detailed analysis data
    results_json = models.JSONField(default=dict)
    ai_summary = models.TextField(default='', blank=True)
    description = models.TextField(blank=True, null=True)
    detected_scenes = models.JSONField(default=list, blank=True)
    
    # Feature breakdown scores (from ML pipeline)
    engagement_score = models.FloatField(default=0)
    sentiment_score = models.FloatField(default=0)
    audio_score = models.FloatField(default=0)
    video_quality_score = models.FloatField(default=0)
    duration_score = models.FloatField(default=0)
    pacing_score = models.FloatField(default=0)
    
    # Recommendations stored as JSON
    recommendations = models.JSONField(default=list, blank=True)
    
    class Meta:
        ordering = ['-uploaded_at']
    
    def __str__(self):
        return f"Analysis #{self.id} by {self.user.username} ({self.uploaded_at})"
    