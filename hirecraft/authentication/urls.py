from django.urls import path
from . import views

urlpatterns = [
    path('api/auth/signup/', views.signup, name='signup'),
    path('api/auth/login/', views.login, name='login'),
    path('api/auth/verify-otp/', views.verify_otp, name='verify_otp'),
    path('api/auth/google-login/', views.google_login, name='google_login'),
    path('api/auth/resend-otp/', views.resend_otp, name='resend_otp'),

    path('api/resume/upload/', views.upload_resume, name='upload_resume'),
    path('api/resume/<str:resume_id>/', views.get_resume_analysis, name='get_resume_analysis'),
    path('api/resume/', views.get_all_resumes, name='get_all_resumes'),
    path('api/resume/<str:resume_id>/delete/', views.delete_resume, name='delete_resume'),
    path('api/resume/<str:resume_id>/reanalyze/', views.reanalyze_resume, name='reanalyze_resume'),
    
    # AI Features URLs
    path('api/ai/cover-letter/', views.generate_cover_letter, name='generate_cover_letter'),
    path('api/ai/suggest-keywords/', views.suggest_keywords, name='suggest_keywords'),

     # PDF Tools
    path('api/tools/pdf-to-docx/', views.pdf_to_docx, name='pdf_to_docx'),
    path('api/tools/docx-to-pdf/', views.docx_to_pdf, name='docx_to_pdf'),
    path('api/tools/compress-pdf/', views.compress_pdf, name='compress_pdf'),
    path('api/tools/merge-pdfs/', views.merge_pdfs, name='merge_pdfs'),
    path('api/tools/split-pdf/', views.split_pdf, name='split_pdf'),
    
    # Image Tools
    path('api/tools/image-to-pdf/', views.image_to_pdf, name='image_to_pdf'),
    path('api/tools/compress-image/', views.compress_image, name='compress_image'),
    path('api/tools/convert-image/', views.convert_image_format, name='convert_image'),
    
    # History & Management
    path('api/tools/history/', views.get_conversion_history, name='conversion_history'),
    path('api/tools/conversion/<uuid:conversion_id>/delete/', views.delete_conversion, name='delete_conversion'),
]