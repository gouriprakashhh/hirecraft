from django.db import models
from django.contrib.auth.hashers import make_password, check_password
import uuid

class User(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True)
    password = models.CharField(max_length=255, null=True, blank=True)
    full_name = models.CharField(max_length=255)
    google_id = models.CharField(max_length=255, null=True, blank=True, unique=True)
    is_email_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def set_password(self, raw_password):
        self.password = make_password(raw_password)

    def check_password(self, raw_password):
        return check_password(raw_password, self.password)

    def __str__(self):
        return self.email

    class Meta:
        db_table = 'users'


class OTP(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField()
    otp_code = models.CharField(max_length=6)
    is_used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    def __str__(self):
        return f"{self.email} - {self.otp_code}"

    class Meta:
        db_table = 'otps'


class Resume(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='resumes')
    file = models.FileField(upload_to='resumes/')
    original_filename = models.CharField(max_length=255)
    file_size = models.IntegerField()
    file_type = models.CharField(max_length=50)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    
    # Analysis Results
    ats_score = models.IntegerField(null=True, blank=True)
    extracted_text = models.TextField(null=True, blank=True)
    analysis_data = models.JSONField(null=True, blank=True)
    is_analyzed = models.BooleanField(default=False)
    analyzed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.user.email} - {self.original_filename}"

    class Meta:
        db_table = 'resumes'
        ordering = ['-uploaded_at']


class ResumeAnalysis(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    resume = models.OneToOneField(Resume, on_delete=models.CASCADE, related_name='detailed_analysis')
    
    # Scores
    ats_score = models.IntegerField()
    formatting_score = models.IntegerField(null=True, blank=True)
    content_score = models.IntegerField(null=True, blank=True)
    keyword_score = models.IntegerField(null=True, blank=True)
    
    # Extracted Information
    contact_info = models.JSONField(null=True, blank=True)
    skills = models.JSONField(null=True, blank=True)
    experience = models.JSONField(null=True, blank=True)
    education = models.JSONField(null=True, blank=True)
    certifications = models.JSONField(null=True, blank=True)
    
    # Analysis Details
    keywords_found = models.JSONField(null=True, blank=True)
    keywords_missing = models.JSONField(null=True, blank=True)
    strengths = models.JSONField(null=True, blank=True)
    weaknesses = models.JSONField(null=True, blank=True)
    suggestions = models.JSONField(null=True, blank=True)
    
    # AI Insights
    summary = models.TextField(null=True, blank=True)
    job_match_percentage = models.IntegerField(null=True, blank=True)
    recommended_improvements = models.JSONField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Analysis for {self.resume.original_filename}"

    class Meta:
        db_table = 'resume_analyses'


# Add this to your existing models.py file

import uuid
from django.db import models
from django.contrib.auth.hashers import make_password, check_password

# Your existing models (User, OTP, Resume, ResumeAnalysis) should remain here

class DocumentConversion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey('User', on_delete=models.CASCADE, related_name='conversions')
    tool_type = models.CharField(max_length=50)  # 'pdf_to_docx', 'image_to_pdf', etc.
    original_file = models.FileField(upload_to='conversions/original/')
    converted_file = models.FileField(upload_to='conversions/converted/', null=True, blank=True)
    original_filename = models.CharField(max_length=255)
    converted_filename = models.CharField(max_length=255, null=True, blank=True)
    file_size_original = models.IntegerField()
    file_size_converted = models.IntegerField(null=True, blank=True)
    status = models.CharField(max_length=20, default='pending')  # pending, completed, failed
    error_message = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'document_conversions'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.tool_type} - {self.original_filename}"