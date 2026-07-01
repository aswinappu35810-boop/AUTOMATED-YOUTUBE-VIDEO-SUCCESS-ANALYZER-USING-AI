# forms.py
from django import forms
from .models import VideoAnalysis

class VideoUploadForm(forms.ModelForm):
    class Meta:
        model = VideoAnalysis
        fields = ['video']  # Only video field, user will be set in view