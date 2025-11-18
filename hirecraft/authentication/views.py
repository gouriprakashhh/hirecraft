from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from datetime import timedelta
from django.core.files.storage import default_storage
from django.core.mail import send_mail
from django.conf import settings
import json
import random
import string
import jwt
import os
from google.oauth2 import id_token
from google.auth.transport import requests
from .models import User, OTP, Resume, ResumeAnalysis
from .resume_service import ResumeAnalyzerService


# ==================== UTILITY FUNCTIONS ====================

def generate_otp():
    return ''.join(random.choices(string.digits, k=6))


def send_otp_email(email, otp_code):
    subject = 'Your OTP Code'
    message = f'Your OTP code is: {otp_code}\n\nThis code will expire in 10 minutes.'
    from_email = settings.EMAIL_HOST_USER
    recipient_list = [email]
    send_mail(subject, message, from_email, recipient_list)


def generate_jwt_token(user_id):
    payload = {
        'user_id': str(user_id),
        'exp': timezone.now() + timedelta(days=30),
        'iat': timezone.now()
    }
    token = jwt.encode(payload, settings.SECRET_KEY, algorithm='HS256')
    return token


def verify_token(request):
    """Verify JWT token and return user"""
    auth_header = request.headers.get('Authorization', '')
    if not auth_header.startswith('Bearer '):
        return None
    
    token = auth_header.split(' ')[1]
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=['HS256'])
        user = User.objects.get(id=payload['user_id'])
        return user
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError, User.DoesNotExist):
        return None


# ==================== AUTHENTICATION VIEWS ====================

@csrf_exempt
@require_http_methods(["POST"])
def signup(request):
    try:
        data = json.loads(request.body)
        email = data.get('email')
        password = data.get('password')
        full_name = data.get('full_name')

        if not email or not password or not full_name:
            return JsonResponse({'error': 'All fields are required'}, status=400)

        if User.objects.filter(email=email).exists():
            return JsonResponse({'error': 'Email already exists'}, status=400)

        # Create user
        user = User.objects.create(
            email=email,
            full_name=full_name
        )
        user.set_password(password)
        user.save()

        # Generate and send OTP
        otp_code = generate_otp()
        OTP.objects.create(
            email=email,
            otp_code=otp_code,
            expires_at=timezone.now() + timedelta(minutes=10)
        )
        
        send_otp_email(email, otp_code)

        return JsonResponse({
            'message': 'Signup successful. Please verify your email with OTP.',
            'user_id': str(user.id)
        }, status=201)

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def verify_otp(request):
    try:
        data = json.loads(request.body)
        email = data.get('email')
        otp_code = data.get('otp_code')

        if not email or not otp_code:
            return JsonResponse({'error': 'Email and OTP are required'}, status=400)

        otp = OTP.objects.filter(
            email=email,
            otp_code=otp_code,
            is_used=False,
            expires_at__gt=timezone.now()
        ).first()

        if not otp:
            return JsonResponse({'error': 'Invalid or expired OTP'}, status=400)

        # Mark OTP as used
        otp.is_used = True
        otp.save()

        # Mark user as verified
        user = User.objects.get(email=email)
        user.is_email_verified = True
        user.save()

        # Generate JWT token
        token = generate_jwt_token(user.id)

        return JsonResponse({
            'message': 'Email verified successfully',
            'token': token,
            'user': {
                'id': str(user.id),
                'email': user.email,
                'full_name': user.full_name
            }
        }, status=200)

    except User.DoesNotExist:
        return JsonResponse({'error': 'User not found'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def login(request):
    try:
        data = json.loads(request.body)
        email = data.get('email')
        password = data.get('password')

        if not email or not password:
            return JsonResponse({'error': 'Email and password are required'}, status=400)

        user = User.objects.filter(email=email).first()

        if not user or not user.check_password(password):
            return JsonResponse({'error': 'Invalid credentials'}, status=401)

        if not user.is_email_verified:
            return JsonResponse({'error': 'Please verify your email first'}, status=403)

        # Generate JWT token
        token = generate_jwt_token(user.id)

        return JsonResponse({
            'message': 'Login successful',
            'token': token,
            'user': {
                'id': str(user.id),
                'email': user.email,
                'full_name': user.full_name
            }
        }, status=200)

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def google_login(request):
    try:
        data = json.loads(request.body)
        token = data.get('id_token')

        if not token:
            return JsonResponse({'error': 'ID token is required'}, status=400)

        # Verify Google token
        idinfo = id_token.verify_oauth2_token(
            token, 
            requests.Request(), 
            settings.GOOGLE_CLIENT_ID
        )

        google_id = idinfo['sub']
        email = idinfo['email']
        full_name = idinfo.get('name', '')

        # Check if user exists
        user = User.objects.filter(google_id=google_id).first()

        if not user:
            # Check if email already exists
            user = User.objects.filter(email=email).first()
            if user:
                # Link Google account
                user.google_id = google_id
            else:
                # Create new user
                user = User.objects.create(
                    email=email,
                    full_name=full_name,
                    google_id=google_id,
                    is_email_verified=True
                )
            user.save()

        # Generate JWT token
        jwt_token = generate_jwt_token(user.id)

        return JsonResponse({
            'message': 'Google login successful',
            'token': jwt_token,
            'user': {
                'id': str(user.id),
                'email': user.email,
                'full_name': user.full_name
            }
        }, status=200)

    except ValueError:
        return JsonResponse({'error': 'Invalid token'}, status=400)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def resend_otp(request):
    try:
        data = json.loads(request.body)
        email = data.get('email')

        if not email:
            return JsonResponse({'error': 'Email is required'}, status=400)

        user = User.objects.filter(email=email).first()
        if not user:
            return JsonResponse({'error': 'User not found'}, status=404)

        # Generate and send new OTP
        otp_code = generate_otp()
        OTP.objects.create(
            email=email,
            otp_code=otp_code,
            expires_at=timezone.now() + timedelta(minutes=10)
        )
        
        send_otp_email(email, otp_code)

        return JsonResponse({'message': 'OTP sent successfully'}, status=200)

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


# ==================== RESUME MANAGEMENT VIEWS ====================

@csrf_exempt
@require_http_methods(["POST"])
def upload_resume(request):
    """Upload and analyze resume"""
    try:
        user = verify_token(request)
        if not user:
            return JsonResponse({'error': 'Unauthorized'}, status=401)

        if 'resume' not in request.FILES:
            return JsonResponse({'error': 'No resume file provided'}, status=400)

        resume_file = request.FILES['resume']
        job_description = request.POST.get('job_description', '')

        # Get file extension
        file_name = resume_file.name.lower()
        file_ext = os.path.splitext(file_name)[1]

        # Validate file type by extension (more reliable than MIME type)
        allowed_extensions = ['.pdf', '.docx']
        if file_ext not in allowed_extensions:
            return JsonResponse({
                'error': f'Only PDF and DOCX files are allowed. Your file type: {file_ext}'
            }, status=400)

        # Also check MIME type as secondary validation
        allowed_mime_types = [
            'application/pdf',
            'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            'application/msword',  # for older .doc files
            'application/octet-stream'  # sometimes mobile uploads use this
        ]
        
        # Log for debugging
        print(f"File: {file_name}")
        print(f"Extension: {file_ext}")
        print(f"Content Type: {resume_file.content_type}")
        print(f"Size: {resume_file.size}")

        # More lenient MIME type check - if extension is correct, allow it
        if file_ext in allowed_extensions:
            # Extension is correct, proceed
            pass
        elif resume_file.content_type not in allowed_mime_types:
            return JsonResponse({
                'error': f'Invalid file format. Content type: {resume_file.content_type}'
            }, status=400)

        # Validate file size (10MB max)
        if resume_file.size > 10 * 1024 * 1024:
            return JsonResponse({'error': 'File size should not exceed 10MB'}, status=400)

        # Validate minimum file size (1KB)
        if resume_file.size < 1024:
            return JsonResponse({'error': 'File is too small. Please upload a valid resume.'}, status=400)

        # Create Resume record
        resume = Resume.objects.create(
            user=user,
            file=resume_file,
            original_filename=resume_file.name,
            file_size=resume_file.size,
            file_type=resume_file.content_type
        )

        # Extract text and analyze
        analyzer = ResumeAnalyzerService()
        
        # Reset file pointer
        resume_file.seek(0)
        
        # Determine actual file type for extraction
        actual_content_type = resume_file.content_type
        if file_ext == '.pdf':
            actual_content_type = 'application/pdf'
        elif file_ext == '.docx':
            actual_content_type = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
        
        extracted_text = analyzer.extract_text(resume_file, actual_content_type)
        
        if not extracted_text or len(extracted_text.strip()) < 50:
            resume.delete()  # Clean up
            return JsonResponse({
                'error': 'Could not extract text from resume. Please ensure the file is not corrupted.'
            }, status=400)
        
        # Analyze with Gemini
        analysis_data = analyzer.analyze_with_gemini(
            extracted_text, 
            job_description if job_description else None
        )

        # Update resume record
        resume.extracted_text = extracted_text
        resume.ats_score = analysis_data.get('ats_score', 0)
        resume.analysis_data = analysis_data
        resume.is_analyzed = True
        resume.analyzed_at = timezone.now()
        resume.save()

        # Create detailed analysis record
        ResumeAnalysis.objects.create(
            resume=resume,
            ats_score=analysis_data.get('ats_score', 0),
            formatting_score=analysis_data.get('formatting_score'),
            content_score=analysis_data.get('content_score'),
            keyword_score=analysis_data.get('keyword_score'),
            contact_info=analysis_data.get('contact_info'),
            skills=analysis_data.get('skills'),
            experience=analysis_data.get('experience'),
            education=analysis_data.get('education'),
            certifications=analysis_data.get('certifications'),
            keywords_found=analysis_data.get('keywords_found'),
            keywords_missing=analysis_data.get('keywords_missing'),
            strengths=analysis_data.get('strengths'),
            weaknesses=analysis_data.get('weaknesses'),
            suggestions=analysis_data.get('suggestions'),
            summary=analysis_data.get('summary'),
            job_match_percentage=analysis_data.get('job_match_percentage'),
            recommended_improvements=analysis_data.get('recommended_improvements')
        )

        return JsonResponse({
            'message': 'Resume analyzed successfully',
            'resume_id': str(resume.id),
            'analysis': analysis_data
        }, status=201)

    except Exception as e:
        print(f"Error in upload_resume: {str(e)}")  # Log the error
        import traceback
        traceback.print_exc()  # Print full traceback for debugging
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["GET"])
def get_resume_analysis(request, resume_id):
    """Get detailed analysis of a resume"""
    try:
        user = verify_token(request)
        if not user:
            return JsonResponse({'error': 'Unauthorized'}, status=401)

        resume = Resume.objects.filter(id=resume_id, user=user).first()
        if not resume:
            return JsonResponse({'error': 'Resume not found'}, status=404)

        if not resume.is_analyzed:
            return JsonResponse({'error': 'Resume not yet analyzed'}, status=400)

        try:
            detailed_analysis = resume.detailed_analysis
        except ResumeAnalysis.DoesNotExist:
            detailed_analysis = None

        response_data = {
            'resume': {
                'id': str(resume.id),
                'filename': resume.original_filename,
                'uploaded_at': resume.uploaded_at.isoformat(),
                'ats_score': resume.ats_score,
                'file_url': request.build_absolute_uri(resume.file.url) if resume.file else None
            },
            'analysis': resume.analysis_data
        }

        if detailed_analysis:
            response_data['detailed_analysis'] = {
                'formatting_score': detailed_analysis.formatting_score,
                'content_score': detailed_analysis.content_score,
                'keyword_score': detailed_analysis.keyword_score,
                'contact_info': detailed_analysis.contact_info,
                'skills': detailed_analysis.skills,
                'experience': detailed_analysis.experience,
                'education': detailed_analysis.education,
                'certifications': detailed_analysis.certifications,
                'keywords_found': detailed_analysis.keywords_found,
                'keywords_missing': detailed_analysis.keywords_missing,
                'strengths': detailed_analysis.strengths,
                'weaknesses': detailed_analysis.weaknesses,
                'suggestions': detailed_analysis.suggestions,
                'summary': detailed_analysis.summary,
                'job_match_percentage': detailed_analysis.job_match_percentage,
                'recommended_improvements': detailed_analysis.recommended_improvements
            }

        return JsonResponse(response_data, status=200)

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["GET"])
def get_all_resumes(request):
    """Get all resumes for the authenticated user"""
    try:
        user = verify_token(request)
        if not user:
            return JsonResponse({'error': 'Unauthorized'}, status=401)

        resumes = Resume.objects.filter(user=user).order_by('-uploaded_at')
        
        resume_list = []
        for resume in resumes:
            resume_list.append({
                'id': str(resume.id),
                'filename': resume.original_filename,
                'uploaded_at': resume.uploaded_at.isoformat(),
                'ats_score': resume.ats_score,
                'is_analyzed': resume.is_analyzed,
                'file_size': resume.file_size,
                'file_type': resume.file_type
            })

        return JsonResponse({'resumes': resume_list}, status=200)

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["DELETE"])
def delete_resume(request, resume_id):
    """Delete a resume"""
    try:
        user = verify_token(request)
        if not user:
            return JsonResponse({'error': 'Unauthorized'}, status=401)

        resume = Resume.objects.filter(id=resume_id, user=user).first()
        if not resume:
            return JsonResponse({'error': 'Resume not found'}, status=404)

        # Delete file from storage
        if resume.file:
            default_storage.delete(resume.file.name)

        resume.delete()

        return JsonResponse({'message': 'Resume deleted successfully'}, status=200)

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def generate_cover_letter(request):
    """Generate cover letter based on resume"""
    try:
        user = verify_token(request)
        if not user:
            return JsonResponse({'error': 'Unauthorized'}, status=401)

        data = json.loads(request.body)
        resume_id = data.get('resume_id')
        job_description = data.get('job_description', '')

        if not resume_id:
            return JsonResponse({'error': 'Resume ID is required'}, status=400)

        resume = Resume.objects.filter(id=resume_id, user=user).first()
        if not resume:
            return JsonResponse({'error': 'Resume not found'}, status=404)

        if not resume.extracted_text:
            return JsonResponse({'error': 'Resume text not available'}, status=400)

        analyzer = ResumeAnalyzerService()
        result = analyzer.generate_cover_letter(resume.extracted_text, job_description)

        return JsonResponse(result, status=200)

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def suggest_keywords(request):
    """Suggest keywords for a job description"""
    try:
        user = verify_token(request)
        if not user:
            return JsonResponse({'error': 'Unauthorized'}, status=401)

        data = json.loads(request.body)
        job_description = data.get('job_description', '')

        if not job_description:
            return JsonResponse({'error': 'Job description is required'}, status=400)

        analyzer = ResumeAnalyzerService()
        result = analyzer.suggest_keywords(job_description)

        return JsonResponse(result, status=200)

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def reanalyze_resume(request, resume_id):
    """Reanalyze an existing resume with new job description"""
    try:
        user = verify_token(request)
        if not user:
            return JsonResponse({'error': 'Unauthorized'}, status=401)

        data = json.loads(request.body)
        job_description = data.get('job_description', '')

        resume = Resume.objects.filter(id=resume_id, user=user).first()
        if not resume:
            return JsonResponse({'error': 'Resume not found'}, status=404)

        if not resume.extracted_text:
            return JsonResponse({'error': 'Resume text not available'}, status=400)

        analyzer = ResumeAnalyzerService()
        analysis_data = analyzer.analyze_with_gemini(
            resume.extracted_text, 
            job_description if job_description else None
        )

        # Update resume analysis
        resume.ats_score = analysis_data.get('ats_score', 0)
        resume.analysis_data = analysis_data
        resume.analyzed_at = timezone.now()
        resume.save()

        # Update or create detailed analysis
        try:
            detailed_analysis = resume.detailed_analysis
            detailed_analysis.ats_score = analysis_data.get('ats_score', 0)
            detailed_analysis.formatting_score = analysis_data.get('formatting_score')
            detailed_analysis.content_score = analysis_data.get('content_score')
            detailed_analysis.keyword_score = analysis_data.get('keyword_score')
            detailed_analysis.job_match_percentage = analysis_data.get('job_match_percentage')
            detailed_analysis.keywords_found = analysis_data.get('keywords_found')
            detailed_analysis.keywords_missing = analysis_data.get('keywords_missing')
            detailed_analysis.strengths = analysis_data.get('strengths')
            detailed_analysis.weaknesses = analysis_data.get('weaknesses')
            detailed_analysis.suggestions = analysis_data.get('suggestions')
            detailed_analysis.recommended_improvements = analysis_data.get('recommended_improvements')
            detailed_analysis.summary = analysis_data.get('summary')
            detailed_analysis.save()
        except ResumeAnalysis.DoesNotExist:
            # Create new detailed analysis if it doesn't exist
            ResumeAnalysis.objects.create(
                resume=resume,
                ats_score=analysis_data.get('ats_score', 0),
                formatting_score=analysis_data.get('formatting_score'),
                content_score=analysis_data.get('content_score'),
                keyword_score=analysis_data.get('keyword_score'),
                contact_info=analysis_data.get('contact_info'),
                skills=analysis_data.get('skills'),
                experience=analysis_data.get('experience'),
                education=analysis_data.get('education'),
                certifications=analysis_data.get('certifications'),
                keywords_found=analysis_data.get('keywords_found'),
                keywords_missing=analysis_data.get('keywords_missing'),
                strengths=analysis_data.get('strengths'),
                weaknesses=analysis_data.get('weaknesses'),
                suggestions=analysis_data.get('suggestions'),
                summary=analysis_data.get('summary'),
                job_match_percentage=analysis_data.get('job_match_percentage'),
                recommended_improvements=analysis_data.get('recommended_improvements')
            )

        return JsonResponse({
            'message': 'Resume reanalyzed successfully',
            'analysis': analysis_data
        }, status=200)

    except Exception as e:
        print(f"Error in reanalyze_resume: {str(e)}")
        import traceback
        traceback.print_exc()
        return JsonResponse({'error': str(e)}, status=500)
    


from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.core.files.storage import default_storage
from django.core.files import File
import json
import os
import uuid
from PIL import Image
import PyPDF2
import io
import zipfile
from datetime import datetime
import traceback

from .models import User, DocumentConversion



# ==================== UTILITY FUNCTIONS ====================

def get_file_extension(filename):
    return os.path.splitext(filename)[1].lower()


# ==================== PDF TOOLS ====================

@csrf_exempt
@require_http_methods(["POST"])
def pdf_to_docx(request):
    """Convert PDF to DOCX with multiple fallback methods"""
    temp_pdf_path = None
    temp_docx_path = None
    
    try:
        user = verify_token(request)
        if not user:
            return JsonResponse({'error': 'Unauthorized'}, status=401)

        if 'file' not in request.FILES:
            return JsonResponse({'error': 'No file provided'}, status=400)

        pdf_file = request.FILES['file']
        
        if not pdf_file.name.lower().endswith('.pdf'):
            return JsonResponse({'error': 'Only PDF files are allowed'}, status=400)

        # Validate file size (max 50MB)
        if pdf_file.size > 50 * 1024 * 1024:
            return JsonResponse({'error': 'File too large. Maximum size is 50MB'}, status=400)

        # Create conversion record
        conversion = DocumentConversion.objects.create(
            user=user,
            tool_type='pdf_to_docx',
            original_file=pdf_file,
            original_filename=pdf_file.name,
            file_size_original=pdf_file.size
        )

        try:
            # Save PDF temporarily
            temp_pdf_path = f'/tmp/{uuid.uuid4()}.pdf'
            temp_docx_path = f'/tmp/{uuid.uuid4()}.docx'
            
            with open(temp_pdf_path, 'wb') as f:
                for chunk in pdf_file.chunks():
                    f.write(chunk)
            
            print(f"Saved PDF to: {temp_pdf_path}")
            print(f"File size: {os.path.getsize(temp_pdf_path)} bytes")
            
            # Try Method 1: pdf2docx
            try:
                from pdf2docx import Converter
                print("Attempting conversion with pdf2docx...")
                
                cv = Converter(temp_pdf_path)
                cv.convert(temp_docx_path, start=0, end=None)
                cv.close()
                print("Conversion successful with pdf2docx")
                
            except Exception as e:
                print(f"pdf2docx failed: {str(e)}")
                print("Trying fallback method with pypdf2 + docx...")
                
                # Method 2: Fallback - Extract text and create DOCX
                from docx import Document
                
                # Extract text from PDF
                reader = PyPDF2.PdfReader(temp_pdf_path)
                doc = Document()
                
                for page_num, page in enumerate(reader.pages):
                    text = page.extract_text()
                    if text.strip():
                        doc.add_paragraph(text)
                        if page_num < len(reader.pages) - 1:
                            doc.add_page_break()
                
                doc.save(temp_docx_path)
                print("Conversion successful with fallback method")
            
            # Verify the DOCX file was created
            if not os.path.exists(temp_docx_path) or os.path.getsize(temp_docx_path) == 0:
                raise Exception("Conversion failed: Output file is empty or missing")
            
            # Save converted file
            converted_filename = pdf_file.name.replace('.pdf', '.docx')
            with open(temp_docx_path, 'rb') as f:
                conversion.converted_file.save(converted_filename, File(f))
            
            conversion.converted_filename = converted_filename
            conversion.file_size_converted = os.path.getsize(temp_docx_path)
            conversion.status = 'completed'
            conversion.save()
            
            print(f"Saved converted file: {converted_filename}")
            
            return JsonResponse({
                'message': 'Conversion successful',
                'conversion_id': str(conversion.id),
                'download_url': request.build_absolute_uri(conversion.converted_file.url),
                'filename': converted_filename,
                'file_size': conversion.file_size_converted
            }, status=200)
            
        except Exception as e:
            error_details = traceback.format_exc()
            print(f"Conversion error: {str(e)}")
            print(f"Traceback: {error_details}")
            
            conversion.status = 'failed'
            conversion.error_message = str(e)
            conversion.save()
            return JsonResponse({'error': f'Conversion failed: {str(e)}'}, status=500)
            
        finally:
            # Cleanup temporary files
            if temp_pdf_path and os.path.exists(temp_pdf_path):
                try:
                    os.remove(temp_pdf_path)
                except:
                    pass
            if temp_docx_path and os.path.exists(temp_docx_path):
                try:
                    os.remove(temp_docx_path)
                except:
                    pass

    except Exception as e:
        print(f"Outer error: {str(e)}")
        print(traceback.format_exc())
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def docx_to_pdf(request):
    """Convert DOCX to PDF - Platform specific"""
    temp_docx_path = None
    temp_pdf_path = None
    
    try:
        user = verify_token(request)
        if not user:
            return JsonResponse({'error': 'Unauthorized'}, status=401)

        if 'file' not in request.FILES:
            return JsonResponse({'error': 'No file provided'}, status=400)

        docx_file = request.FILES['file']
        
        if not docx_file.name.lower().endswith('.docx'):
            return JsonResponse({'error': 'Only DOCX files are allowed'}, status=400)

        if docx_file.size > 50 * 1024 * 1024:
            return JsonResponse({'error': 'File too large. Maximum size is 50MB'}, status=400)

        conversion = DocumentConversion.objects.create(
            user=user,
            tool_type='docx_to_pdf',
            original_file=docx_file,
            original_filename=docx_file.name,
            file_size_original=docx_file.size
        )

        try:
            temp_docx_path = f'/tmp/{uuid.uuid4()}.docx'
            temp_pdf_path = f'/tmp/{uuid.uuid4()}.pdf'
            
            with open(temp_docx_path, 'wb') as f:
                for chunk in docx_file.chunks():
                    f.write(chunk)
            
            print(f"Saved DOCX to: {temp_docx_path}")
            
            # Check platform and use appropriate method
            import platform
            system = platform.system()
            
            if system == "Windows":
                # Use docx2pdf for Windows
                from docx2pdf import convert
                convert(temp_docx_path, temp_pdf_path)
                
            else:
                # Use LibreOffice for Linux/Mac
                import subprocess
                result = subprocess.run([
                    'libreoffice',
                    '--headless',
                    '--convert-to', 'pdf',
                    '--outdir', '/tmp',
                    temp_docx_path
                ], capture_output=True, text=True, timeout=30)
                
                if result.returncode != 0:
                    raise Exception(f"LibreOffice conversion failed: {result.stderr}")
                
                # LibreOffice creates file with original name
                expected_pdf = temp_docx_path.replace('.docx', '.pdf')
                if os.path.exists(expected_pdf):
                    os.rename(expected_pdf, temp_pdf_path)
            
            if not os.path.exists(temp_pdf_path) or os.path.getsize(temp_pdf_path) == 0:
                raise Exception("Conversion failed: Output file is empty or missing")
            
            converted_filename = docx_file.name.replace('.docx', '.pdf')
            with open(temp_pdf_path, 'rb') as f:
                conversion.converted_file.save(converted_filename, File(f))
            
            conversion.converted_filename = converted_filename
            conversion.file_size_converted = os.path.getsize(temp_pdf_path)
            conversion.status = 'completed'
            conversion.save()
            
            return JsonResponse({
                'message': 'Conversion successful',
                'conversion_id': str(conversion.id),
                'download_url': request.build_absolute_uri(conversion.converted_file.url),
                'filename': converted_filename,
                'file_size': conversion.file_size_converted
            }, status=200)
            
        except Exception as e:
            print(f"Conversion error: {str(e)}")
            print(traceback.format_exc())
            
            conversion.status = 'failed'
            conversion.error_message = str(e)
            conversion.save()
            return JsonResponse({'error': f'Conversion failed: {str(e)}'}, status=500)
            
        finally:
            if temp_docx_path and os.path.exists(temp_docx_path):
                try:
                    os.remove(temp_docx_path)
                except:
                    pass
            if temp_pdf_path and os.path.exists(temp_pdf_path):
                try:
                    os.remove(temp_pdf_path)
                except:
                    pass

    except Exception as e:
        print(f"Outer error: {str(e)}")
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def compress_pdf(request):
    """Compress PDF file"""
    temp_input = None
    temp_output = None
    
    try:
        user = verify_token(request)
        if not user:
            return JsonResponse({'error': 'Unauthorized'}, status=401)

        if 'file' not in request.FILES:
            return JsonResponse({'error': 'No file provided'}, status=400)

        pdf_file = request.FILES['file']
        
        if not pdf_file.name.lower().endswith('.pdf'):
            return JsonResponse({'error': 'Only PDF files are allowed'}, status=400)

        conversion = DocumentConversion.objects.create(
            user=user,
            tool_type='compress_pdf',
            original_file=pdf_file,
            original_filename=pdf_file.name,
            file_size_original=pdf_file.size
        )

        try:
            temp_input = f'/tmp/{uuid.uuid4()}.pdf'
            temp_output = f'/tmp/{uuid.uuid4()}_compressed.pdf'
            
            with open(temp_input, 'wb') as f:
                for chunk in pdf_file.chunks():
                    f.write(chunk)
            
            reader = PyPDF2.PdfReader(temp_input)
            writer = PyPDF2.PdfWriter()
            
            for page in reader.pages:
                page.compress_content_streams()
                writer.add_page(page)
            
            with open(temp_output, 'wb') as f:
                writer.write(f)
            
            converted_filename = pdf_file.name.replace('.pdf', '_compressed.pdf')
            with open(temp_output, 'rb') as f:
                conversion.converted_file.save(converted_filename, File(f))
            
            conversion.converted_filename = converted_filename
            conversion.file_size_converted = os.path.getsize(temp_output)
            conversion.status = 'completed'
            conversion.save()
            
            compression_ratio = (1 - conversion.file_size_converted / conversion.file_size_original) * 100
            
            return JsonResponse({
                'message': 'Compression successful',
                'conversion_id': str(conversion.id),
                'download_url': request.build_absolute_uri(conversion.converted_file.url),
                'filename': converted_filename,
                'original_size': conversion.file_size_original,
                'compressed_size': conversion.file_size_converted,
                'compression_ratio': f'{compression_ratio:.1f}%'
            }, status=200)
            
        except Exception as e:
            conversion.status = 'failed'
            conversion.error_message = str(e)
            conversion.save()
            return JsonResponse({'error': f'Compression failed: {str(e)}'}, status=500)
            
        finally:
            if temp_input and os.path.exists(temp_input):
                try:
                    os.remove(temp_input)
                except:
                    pass
            if temp_output and os.path.exists(temp_output):
                try:
                    os.remove(temp_output)
                except:
                    pass

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def merge_pdfs(request):
    """Merge multiple PDF files"""
    temp_files = []
    temp_output = None
    
    try:
        user = verify_token(request)
        if not user:
            return JsonResponse({'error': 'Unauthorized'}, status=401)

        files = request.FILES.getlist('files')
        
        if len(files) < 2:
            return JsonResponse({'error': 'At least 2 PDF files are required'}, status=400)

        for f in files:
            if not f.name.lower().endswith('.pdf'):
                return JsonResponse({'error': 'All files must be PDF'}, status=400)

        conversion = DocumentConversion.objects.create(
            user=user,
            tool_type='merge_pdf',
            original_file=files[0],
            original_filename=f'{len(files)} PDFs',
            file_size_original=sum(f.size for f in files)
        )

        try:
            merger = PyPDF2.PdfMerger()
            
            for pdf_file in files:
                temp_path = f'/tmp/{uuid.uuid4()}.pdf'
                with open(temp_path, 'wb') as f:
                    for chunk in pdf_file.chunks():
                        f.write(chunk)
                merger.append(temp_path)
                temp_files.append(temp_path)
            
            temp_output = f'/tmp/{uuid.uuid4()}_merged.pdf'
            merger.write(temp_output)
            merger.close()
            
            converted_filename = f'merged_{datetime.now().strftime("%Y%m%d_%H%M%S")}.pdf'
            with open(temp_output, 'rb') as f:
                conversion.converted_file.save(converted_filename, File(f))
            
            conversion.converted_filename = converted_filename
            conversion.file_size_converted = os.path.getsize(temp_output)
            conversion.status = 'completed'
            conversion.save()
            
            return JsonResponse({
                'message': 'PDFs merged successfully',
                'conversion_id': str(conversion.id),
                'download_url': request.build_absolute_uri(conversion.converted_file.url),
                'filename': converted_filename,
                'pages_count': len(files),
                'file_size': conversion.file_size_converted
            }, status=200)
            
        except Exception as e:
            conversion.status = 'failed'
            conversion.error_message = str(e)
            conversion.save()
            return JsonResponse({'error': f'Merge failed: {str(e)}'}, status=500)
            
        finally:
            for temp_file in temp_files:
                if os.path.exists(temp_file):
                    try:
                        os.remove(temp_file)
                    except:
                        pass
            if temp_output and os.path.exists(temp_output):
                try:
                    os.remove(temp_output)
                except:
                    pass

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def split_pdf(request):
    """Split PDF into separate pages"""
    temp_input = None
    
    try:
        user = verify_token(request)
        if not user:
            return JsonResponse({'error': 'Unauthorized'}, status=401)

        if 'file' not in request.FILES:
            return JsonResponse({'error': 'No file provided'}, status=400)

        pdf_file = request.FILES['file']
        
        if not pdf_file.name.lower().endswith('.pdf'):
            return JsonResponse({'error': 'Only PDF files are allowed'}, status=400)

        conversion = DocumentConversion.objects.create(
            user=user,
            tool_type='split_pdf',
            original_file=pdf_file,
            original_filename=pdf_file.name,
            file_size_original=pdf_file.size
        )

        try:
            temp_input = f'/tmp/{uuid.uuid4()}.pdf'
            
            with open(temp_input, 'wb') as f:
                for chunk in pdf_file.chunks():
                    f.write(chunk)
            
            reader = PyPDF2.PdfReader(temp_input)
            num_pages = len(reader.pages)
            
            zip_buffer = io.BytesIO()
            with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
                for page_num in range(num_pages):
                    writer = PyPDF2.PdfWriter()
                    writer.add_page(reader.pages[page_num])
                    
                    page_buffer = io.BytesIO()
                    writer.write(page_buffer)
                    page_buffer.seek(0)
                    
                    zip_file.writestr(f'page_{page_num + 1}.pdf', page_buffer.read())
            
            zip_buffer.seek(0)
            
            zip_filename = pdf_file.name.replace('.pdf', '_split.zip')
            conversion.converted_file.save(zip_filename, File(zip_buffer))
            
            conversion.converted_filename = zip_filename
            conversion.file_size_converted = len(zip_buffer.getvalue())
            conversion.status = 'completed'
            conversion.save()
            
            return JsonResponse({
                'message': 'PDF split successfully',
                'conversion_id': str(conversion.id),
                'download_url': request.build_absolute_uri(conversion.converted_file.url),
                'filename': zip_filename,
                'pages_count': num_pages,
                'file_size': conversion.file_size_converted
            }, status=200)
            
        except Exception as e:
            conversion.status = 'failed'
            conversion.error_message = str(e)
            conversion.save()
            return JsonResponse({'error': f'Split failed: {str(e)}'}, status=500)
            
        finally:
            if temp_input and os.path.exists(temp_input):
                try:
                    os.remove(temp_input)
                except:
                    pass

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


# ==================== IMAGE TOOLS ====================

@csrf_exempt
@require_http_methods(["POST"])
def image_to_pdf(request):
    """Convert images to PDF"""
    temp_images = []
    temp_output = None
    
    try:
        user = verify_token(request)
        if not user:
            return JsonResponse({'error': 'Unauthorized'}, status=401)

        files = request.FILES.getlist('files')
        
        if not files:
            return JsonResponse({'error': 'No files provided'}, status=400)

        allowed_formats = ['.jpg', '.jpeg', '.png', '.bmp']
        for f in files:
            if not any(f.name.lower().endswith(fmt) for fmt in allowed_formats):
                return JsonResponse({'error': 'Only image files (JPG, PNG, BMP) are allowed'}, status=400)

        conversion = DocumentConversion.objects.create(
            user=user,
            tool_type='image_to_pdf',
            original_file=files[0],
            original_filename=f'{len(files)} images',
            file_size_original=sum(f.size for f in files)
        )

        try:
            import img2pdf
            
            for img_file in files:
                temp_path = f'/tmp/{uuid.uuid4()}{get_file_extension(img_file.name)}'
                with open(temp_path, 'wb') as f:
                    for chunk in img_file.chunks():
                        f.write(chunk)
                temp_images.append(temp_path)
            
            temp_output = f'/tmp/{uuid.uuid4()}.pdf'
            
            with open(temp_output, 'wb') as f:
                f.write(img2pdf.convert(temp_images))
            
            converted_filename = f'images_{datetime.now().strftime("%Y%m%d_%H%M%S")}.pdf'
            with open(temp_output, 'rb') as f:
                conversion.converted_file.save(converted_filename, File(f))
            
            conversion.converted_filename = converted_filename
            conversion.file_size_converted = os.path.getsize(temp_output)
            conversion.status = 'completed'
            conversion.save()
            
            return JsonResponse({
                'message': 'Images converted successfully',
                'conversion_id': str(conversion.id),
                'download_url': request.build_absolute_uri(conversion.converted_file.url),
                'filename': converted_filename,
                'images_count': len(files),
                'file_size': conversion.file_size_converted
            }, status=200)
            
        except Exception as e:
            conversion.status = 'failed'
            conversion.error_message = str(e)
            conversion.save()
            return JsonResponse({'error': f'Conversion failed: {str(e)}'}, status=500)
            
        finally:
            for temp_img in temp_images:
                if os.path.exists(temp_img):
                    try:
                        os.remove(temp_img)
                    except:
                        pass
            if temp_output and os.path.exists(temp_output):
                try:
                    os.remove(temp_output)
                except:
                    pass

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def compress_image(request):
    """Compress image file"""
    temp_output = None
    
    try:
        user = verify_token(request)
        if not user:
            return JsonResponse({'error': 'Unauthorized'}, status=401)

        if 'file' not in request.FILES:
            return JsonResponse({'error': 'No file provided'}, status=400)

        image_file = request.FILES['file']
        quality = int(request.POST.get('quality', 85))
        
        allowed_formats = ['.jpg', '.jpeg', '.png']
        if not any(image_file.name.lower().endswith(fmt) for fmt in allowed_formats):
            return JsonResponse({'error': 'Only JPG and PNG images are allowed'}, status=400)

        conversion = DocumentConversion.objects.create(
            user=user,
            tool_type='compress_image',
            original_file=image_file,
            original_filename=image_file.name,
            file_size_original=image_file.size
        )

        try:
            img = Image.open(image_file)
            
            if img.mode == 'RGBA':
                img = img.convert('RGB')
            
            temp_output = f'/tmp/{uuid.uuid4()}.jpg'
            img.save(temp_output, 'JPEG', quality=quality, optimize=True)
            
            converted_filename = os.path.splitext(image_file.name)[0] + '_compressed.jpg'
            with open(temp_output, 'rb') as f:
                conversion.converted_file.save(converted_filename, File(f))
            
            conversion.converted_filename = converted_filename
            conversion.file_size_converted = os.path.getsize(temp_output)
            conversion.status = 'completed'
            conversion.save()
            
            compression_ratio = (1 - conversion.file_size_converted / conversion.file_size_original) * 100
            
            return JsonResponse({
                'message': 'Image compressed successfully',
                'conversion_id': str(conversion.id),
                'download_url': request.build_absolute_uri(conversion.converted_file.url),
                'filename': converted_filename,
                'original_size': conversion.file_size_original,
                'compressed_size': conversion.file_size_converted,
                'compression_ratio': f'{compression_ratio:.1f}%'
            }, status=200)
            
        except Exception as e:
            conversion.status = 'failed'
            conversion.error_message = str(e)
            conversion.save()
            return JsonResponse({'error': f'Compression failed: {str(e)}'}, status=500)
            
        finally:
            if temp_output and os.path.exists(temp_output):
                try:
                    os.remove(temp_output)
                except:
                    pass

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def convert_image_format(request):
    """Convert image to different format"""
    temp_output = None
    
    try:
        user = verify_token(request)
        if not user:
            return JsonResponse({'error': 'Unauthorized'}, status=401)

        if 'file' not in request.FILES:
            return JsonResponse({'error': 'No file provided'}, status=400)

        image_file = request.FILES['file']
        output_format = request.POST.get('format', 'png').lower()
        
        if output_format not in ['jpg', 'jpeg', 'png', 'webp']:
            return JsonResponse({'error': 'Invalid output format'}, status=400)

        conversion = DocumentConversion.objects.create(
            user=user,
            tool_type='convert_image',
            original_file=image_file,
            original_filename=image_file.name,
            file_size_original=image_file.size
        )

        try:
            img = Image.open(image_file)
            
            if output_format in ['jpg', 'jpeg'] and img.mode in ['RGBA', 'P']:
                img = img.convert('RGB')
            
            temp_output = f'/tmp/{uuid.uuid4()}.{output_format}'
            
            if output_format in ['jpg', 'jpeg']:
                img.save(temp_output, 'JPEG', quality=95)
            elif output_format == 'png':
                img.save(temp_output, 'PNG')
            elif output_format == 'webp':
                img.save(temp_output, 'WEBP', quality=95)
            
            base_name = os.path.splitext(image_file.name)[0]
            converted_filename = f'{base_name}.{output_format}'
            
            with open(temp_output, 'rb') as f:
                conversion.converted_file.save(converted_filename, File(f))
            
            conversion.converted_filename = converted_filename
            conversion.file_size_converted = os.path.getsize(temp_output)
            conversion.status = 'completed'
            conversion.save()
            
            return JsonResponse({
                'message': 'Image converted successfully',
                'conversion_id': str(conversion.id),
                'download_url': request.build_absolute_uri(conversion.converted_file.url),
                'filename': converted_filename,
                'file_size': conversion.file_size_converted
            }, status=200)
            
        except Exception as e:
            conversion.status = 'failed'
            conversion.error_message = str(e)
            conversion.save()
            return JsonResponse({'error': f'Conversion failed: {str(e)}'}, status=500)
            
        finally:
            if temp_output and os.path.exists(temp_output):
                try:
                    os.remove(temp_output)
                except:
                    pass

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


# ==================== HISTORY & DOWNLOAD ====================

@csrf_exempt
@require_http_methods(["GET"])
def get_conversion_history(request):
    """Get user's conversion history"""
    try:
        user = verify_token(request)
        if not user:
            return JsonResponse({'error': 'Unauthorized'}, status=401)

        conversions = DocumentConversion.objects.filter(user=user).order_by('-created_at')[:50]
        
        history = []
        for conv in conversions:
            history.append({
                'id': str(conv.id),
                'tool_type': conv.tool_type,
                'original_filename': conv.original_filename,
                'converted_filename': conv.converted_filename,
                'file_size_original': conv.file_size_original,
                'file_size_converted': conv.file_size_converted,
                'status': conv.status,
                'created_at': conv.created_at.isoformat(),
                'download_url': request.build_absolute_uri(conv.converted_file.url) if conv.converted_file else None
            })

        return JsonResponse({'conversions': history}, status=200)

    except Exception as e:
        print(f"History error: {str(e)}")
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["DELETE"])
def delete_conversion(request, conversion_id):
    """Delete a conversion record"""
    try:
        user = verify_token(request)
        if not user:
            return JsonResponse({'error': 'Unauthorized'}, status=401)

        conversion = DocumentConversion.objects.filter(id=conversion_id, user=user).first()
        if not conversion:
            return JsonResponse({'error': 'Conversion not found'}, status=404)

        if conversion.original_file:
            try:
                default_storage.delete(conversion.original_file.name)
            except:
                pass
        if conversion.converted_file:
            try:
                default_storage.delete(conversion.converted_file.name)
            except:
                pass

        conversion.delete()

        return JsonResponse({'message': 'Conversion deleted successfully'}, status=200)

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)
