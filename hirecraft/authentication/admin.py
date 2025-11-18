from django.contrib import admin
from .models import User, OTP, Resume,ResumeAnalysis, DocumentConversion

admin.site.register(User)
admin.site.register(OTP)    
admin.site.register(Resume)
admin.site.register(ResumeAnalysis)
admin.site.register(DocumentConversion)
# Register your models here.
