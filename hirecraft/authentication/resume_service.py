import google.generativeai as genai
from django.conf import settings
import PyPDF2
import docx
import json
import re
from io import BytesIO

class ResumeAnalyzerService:
    def __init__(self):
        genai.configure(api_key=settings.GEMINI_API_KEY)
        # Using the latest stable Gemini 2.5 Flash model
        self.model = genai.GenerativeModel('gemini-2.5-flash')

    def extract_text_from_pdf(self, file):
        """Extract text from PDF file"""
        try:
            pdf_reader = PyPDF2.PdfReader(file)
            text = ""
            for page in pdf_reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
            
            if not text.strip():
                raise Exception("No text could be extracted from PDF")
            
            return text.strip()
        except Exception as e:
            raise Exception(f"Error extracting PDF text: {str(e)}")

    def extract_text_from_docx(self, file):
        """Extract text from DOCX file"""
        try:
            doc = docx.Document(file)
            text = ""
            for paragraph in doc.paragraphs:
                text += paragraph.text + "\n"
            
            # Also extract text from tables
            for table in doc.tables:
                for row in table.rows:
                    for cell in row.cells:
                        text += cell.text + "\n"
            
            if not text.strip():
                raise Exception("No text could be extracted from DOCX")
            
            return text.strip()
        except Exception as e:
            raise Exception(f"Error extracting DOCX text: {str(e)}")

    def extract_text(self, file, file_type):
        """Extract text based on file type"""
        try:
            if file_type == 'application/pdf' or file_type == 'application/octet-stream':
                return self.extract_text_from_pdf(file)
            elif file_type in ['application/vnd.openxmlformats-officedocument.wordprocessingml.document', 
                               'application/msword', 
                               'application/octet-stream']:
                return self.extract_text_from_docx(file)
            else:
                raise Exception(f"Unsupported file type: {file_type}")
        except Exception as e:
            raise Exception(f"Error extracting text: {str(e)}")

    def analyze_with_gemini(self, resume_text, job_description=None):
        """Analyze resume using Gemini AI"""
        
        if not resume_text or len(resume_text.strip()) < 50:
            raise Exception("Resume text is too short or empty")
        
        if job_description:
            prompt = f"""
Analyze this resume thoroughly against the job description and provide a detailed ATS analysis in JSON format.

Resume Text:
{resume_text[:10000]}

Job Description:
{job_description[:3000]}

Provide analysis in this EXACT JSON format (ensure valid JSON syntax):
{{
    "ats_score": 85,
    "formatting_score": 90,
    "content_score": 80,
    "keyword_score": 75,
    "job_match_percentage": 85,
    "contact_info": {{
        "email": "extracted@email.com",
        "phone": "+1234567890",
        "location": "City, State",
        "linkedin": "linkedin.com/in/profile",
        "github": "github.com/profile"
    }},
    "skills": {{
        "technical": ["Python", "Django", "React"],
        "soft": ["Communication", "Leadership"],
        "tools": ["Git", "Docker", "AWS"]
    }},
    "experience": [
        {{
            "company": "Company Name",
            "position": "Job Title",
            "duration": "Jan 2020 - Present",
            "responsibilities": ["Responsibility 1", "Responsibility 2"]
        }}
    ],
    "education": [
        {{
            "degree": "Bachelor of Science",
            "institution": "University Name",
            "year": "2020",
            "gpa": "3.8"
        }}
    ],
    "certifications": ["AWS Certified", "Google Cloud"],
    "keywords_found": ["Python", "Django", "API"],
    "keywords_missing": ["Kubernetes", "GraphQL"],
    "strengths": ["Strong technical background", "Relevant experience", "Clear achievements"],
    "weaknesses": ["Missing quantifiable metrics", "Could add more keywords"],
    "suggestions": [
        {{
            "category": "Content",
            "priority": "High",
            "suggestion": "Add more quantifiable achievements with metrics"
        }},
        {{
            "category": "Keywords",
            "priority": "Medium",
            "suggestion": "Include missing keywords from job description"
        }}
    ],
    "summary": "Overall assessment of the resume quality and job fit",
    "recommended_improvements": [
        {{
            "area": "Experience",
            "current": "Basic descriptions",
            "recommended": "Add quantifiable achievements and metrics",
            "impact": "High"
        }}
    ],
    "sections_present": ["Contact", "Experience", "Education", "Skills"],
    "sections_missing": ["Projects", "Certifications"],
    "readability_score": 85,
    "action_verbs_count": 15,
    "quantifiable_achievements": ["Increased sales by 25%", "Reduced costs by 15%"],
    "red_flags": [],
    "industry_alignment": "Strong alignment with tech industry requirements",
    "estimated_experience_level": "Mid-level"
}}

IMPORTANT: Return ONLY valid JSON. No markdown, no extra text, just pure JSON.
"""
        else:
            prompt = f"""
Analyze this resume thoroughly and provide a detailed ATS analysis in JSON format.

Resume Text:
{resume_text[:10000]}

Provide analysis in this EXACT JSON format (ensure valid JSON syntax):
{{
    "ats_score": 85,
    "formatting_score": 90,
    "content_score": 80,
    "keyword_score": 75,
    "contact_info": {{
        "email": "extracted@email.com",
        "phone": "+1234567890",
        "location": "City, State",
        "linkedin": "linkedin.com/in/profile",
        "github": "github.com/profile"
    }},
    "skills": {{
        "technical": ["Python", "Django", "React"],
        "soft": ["Communication", "Leadership"],
        "tools": ["Git", "Docker", "AWS"]
    }},
    "experience": [
        {{
            "company": "Company Name",
            "position": "Job Title",
            "duration": "Jan 2020 - Present",
            "responsibilities": ["Responsibility 1", "Responsibility 2"]
        }}
    ],
    "education": [
        {{
            "degree": "Bachelor of Science",
            "institution": "University Name",
            "year": "2020",
            "gpa": "3.8"
        }}
    ],
    "certifications": ["AWS Certified", "Google Cloud"],
    "keywords_found": ["Python", "Django", "API", "REST"],
    "keywords_missing": ["Kubernetes", "GraphQL", "Microservices"],
    "strengths": ["Strong technical background", "Relevant experience", "Clear achievements"],
    "weaknesses": ["Missing quantifiable metrics", "Could add more keywords", "Resume could be more concise"],
    "suggestions": [
        {{
            "category": "Content",
            "priority": "High",
            "suggestion": "Add more quantifiable achievements with metrics"
        }},
        {{
            "category": "Formatting",
            "priority": "Medium",
            "suggestion": "Use consistent date formats throughout"
        }}
    ],
    "summary": "Overall assessment of the resume quality",
    "recommended_improvements": [
        {{
            "area": "Experience",
            "current": "Basic descriptions",
            "recommended": "Add quantifiable achievements and metrics",
            "impact": "High"
        }}
    ],
    "sections_present": ["Contact", "Experience", "Education", "Skills"],
    "sections_missing": ["Projects", "Certifications"],
    "readability_score": 85,
    "action_verbs_count": 15,
    "quantifiable_achievements": ["Increased efficiency by 30%"],
    "red_flags": [],
    "industry_alignment": "Strong alignment with industry standards",
    "estimated_experience_level": "Mid-level"
}}

IMPORTANT: Return ONLY valid JSON. No markdown, no extra text, just pure JSON.
"""

        try:
            response = self.model.generate_content(prompt)
            response_text = response.text.strip()
            
            # Clean response text
            if response_text.startswith('```json'):
                response_text = response_text[7:]
            elif response_text.startswith('```'):
                response_text = response_text[3:]
            
            if response_text.endswith('```'):
                response_text = response_text[:-3]
            
            response_text = response_text.strip()
            
            # Extract JSON from response
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if json_match:
                analysis_data = json.loads(json_match.group())
            else:
                analysis_data = json.loads(response_text)
            
            # Ensure all required fields exist with defaults
            analysis_data.setdefault('ats_score', 70)
            analysis_data.setdefault('formatting_score', 70)
            analysis_data.setdefault('content_score', 70)
            analysis_data.setdefault('keyword_score', 70)
            analysis_data.setdefault('contact_info', {})
            analysis_data.setdefault('skills', {'technical': [], 'soft': [], 'tools': []})
            analysis_data.setdefault('experience', [])
            analysis_data.setdefault('education', [])
            analysis_data.setdefault('certifications', [])
            analysis_data.setdefault('keywords_found', [])
            analysis_data.setdefault('keywords_missing', [])
            analysis_data.setdefault('strengths', ['Resume analyzed successfully'])
            analysis_data.setdefault('weaknesses', [])
            analysis_data.setdefault('suggestions', [])
            analysis_data.setdefault('summary', 'Resume analysis completed')
            analysis_data.setdefault('job_match_percentage', 0)
            analysis_data.setdefault('recommended_improvements', [])
            
            return analysis_data
            
        except json.JSONDecodeError as e:
            print(f"JSON Decode Error: {str(e)}")
            print(f"Response text: {response_text[:500]}")
            return self._create_fallback_analysis(resume_text)
        except Exception as e:
            print(f"Error analyzing with Gemini: {str(e)}")
            raise Exception(f"Error analyzing with Gemini: {str(e)}")

    def _create_fallback_analysis(self, resume_text):
        """Create a basic analysis if Gemini fails"""
        contact = self._extract_contact_basic(resume_text)
        
        return {
            "ats_score": 70,
            "formatting_score": 75,
            "content_score": 65,
            "keyword_score": 60,
            "contact_info": contact,
            "skills": {
                "technical": [],
                "soft": [],
                "tools": []
            },
            "experience": [],
            "education": [],
            "certifications": [],
            "keywords_found": [],
            "keywords_missing": [],
            "strengths": [
                "Resume successfully uploaded and processed",
                "Basic information extracted"
            ],
            "weaknesses": [
                "Detailed AI analysis temporarily unavailable",
                "Manual review recommended"
            ],
            "suggestions": [
                {
                    "category": "General",
                    "priority": "High",
                    "suggestion": "Try uploading again for complete AI analysis"
                },
                {
                    "category": "Content",
                    "priority": "Medium",
                    "suggestion": "Ensure resume includes quantifiable achievements"
                }
            ],
            "summary": "Resume processed successfully. Basic analysis completed. For detailed AI insights, please try uploading again.",
            "job_match_percentage": 0,
            "recommended_improvements": [
                {
                    "area": "General",
                    "current": "Basic analysis only",
                    "recommended": "Complete AI analysis recommended",
                    "impact": "High"
                }
            ],
            "sections_present": [],
            "sections_missing": [],
            "readability_score": 70,
            "action_verbs_count": 0,
            "quantifiable_achievements": [],
            "red_flags": [],
            "industry_alignment": "Not determined",
            "estimated_experience_level": "Not determined"
        }

    def _extract_contact_basic(self, text):
        """Basic contact information extraction using regex"""
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        phone_pattern = r'[\+\(]?[1-9][0-9 .\-\(\)]{8,}[0-9]'
        linkedin_pattern = r'linkedin\.com/in/[\w-]+'
        github_pattern = r'github\.com/[\w-]+'
        
        email = re.search(email_pattern, text)
        phone = re.search(phone_pattern, text)
        linkedin = re.search(linkedin_pattern, text, re.IGNORECASE)
        github = re.search(github_pattern, text, re.IGNORECASE)
        
        return {
            "email": email.group(0) if email else None,
            "phone": phone.group(0) if phone else None,
            "location": None,
            "linkedin": linkedin.group(0) if linkedin else None,
            "github": github.group(0) if github else None
        }

    def compare_resumes(self, resume_texts):
        """Compare multiple resumes"""
        prompt = f"""
Compare these resumes and provide insights in JSON format.

{resume_texts}

Provide a JSON response with:
{{
    "comparison_summary": "Overall comparison",
    "resume_rankings": [
        {{"rank": 1, "resume_id": "id1", "score": 90, "reason": "Strong technical skills"}},
        {{"rank": 2, "resume_id": "id2", "score": 85, "reason": "Good experience"}}
    ],
    "recommendations": ["recommendation1", "recommendation2"]
}}
"""
        try:
            response = self.model.generate_content(prompt)
            response_text = response.text.strip()
            
            # Clean response
            if response_text.startswith('```json'):
                response_text = response_text[7:]
            elif response_text.startswith('```'):
                response_text = response_text[3:]
            if response_text.endswith('```'):
                response_text = response_text[:-3]
            response_text = response_text.strip()
            
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            
            return {"comparison": response.text}
        except Exception as e:
            raise Exception(f"Error comparing resumes: {str(e)}")

    def generate_cover_letter(self, resume_text, job_description):
        """Generate a cover letter based on resume and job description"""
        prompt = f"""
Based on this resume and job description, generate a professional, personalized cover letter.

Resume Summary:
{resume_text[:4000]}

Job Description:
{job_description[:2500]}

Generate a compelling cover letter (3-4 paragraphs) that:
1. Highlights relevant experience and skills
2. Shows enthusiasm for the role
3. Addresses key job requirements
4. Has a professional tone

Return just the cover letter text, no additional formatting.
"""
        try:
            response = self.model.generate_content(prompt)
            return {
                "cover_letter": response.text.strip(),
                "success": True
            }
        except Exception as e:
            raise Exception(f"Error generating cover letter: {str(e)}")

    def suggest_keywords(self, job_description):
        """Suggest comprehensive keywords based on job description"""
        
        if not job_description or len(job_description.strip()) < 20:
            return {
                "keywords": "Please provide a more detailed job description for better keyword analysis.",
                "success": False
            }
        
        prompt = f"""
You are an expert ATS (Applicant Tracking System) keyword analyzer. Analyze this job description and provide a COMPREHENSIVE, well-organized list of ALL important keywords that should be included in a resume.

Job Description:
{job_description[:5000]}

Provide your analysis in a clear, readable format with these sections:

📋 REQUIRED TECHNICAL SKILLS
List all must-have technical skills, programming languages, frameworks, and technologies mentioned.

🎯 CORE COMPETENCIES  
List key professional competencies and domain knowledge required.

🛠️ TOOLS & PLATFORMS
List all software, tools, platforms, and systems mentioned.

💼 EXPERIENCE REQUIREMENTS
List years of experience, level, and specific experience types needed.

🎓 QUALIFICATIONS & CERTIFICATIONS
List educational requirements and any certifications mentioned.

💡 SOFT SKILLS & ATTRIBUTES
List all soft skills, personal qualities, and behavioral attributes.

📈 KEY RESPONSIBILITIES
List main job duties and responsibilities (as keywords for resume).

🔑 INDUSTRY-SPECIFIC TERMS
List any industry jargon, acronyms, or domain-specific terminology.

✨ BONUS KEYWORDS
List any "nice to have" skills or additional keywords that could strengthen the application.

⚡ ACTION VERBS TO USE
Suggest strong action verbs relevant to this role for resume bullet points.

IMPORTANT: 
- Provide actual extracted keywords, not generic advice
- Be comprehensive - include EVERY relevant keyword from the description
- Format clearly with bullet points or comma-separated lists
- Include both exact matches and related terms
- Make it ready to copy and use in a resume

Return the keywords in a well-formatted, easy-to-read text format with clear section headers and bullet points.
"""
        
        try:
            response = self.model.generate_content(prompt)
            keywords_text = response.text.strip()
            
            # Clean up any markdown formatting
            keywords_text = keywords_text.replace('```', '').strip()
            
            if not keywords_text or len(keywords_text) < 50:
                # Fallback if response is too short
                return {
                    "keywords": self._generate_basic_keywords(job_description),
                    "success": True
                }
            
            return {
                "keywords": keywords_text,
                "success": True
            }
            
        except Exception as e:
            print(f"Error in suggest_keywords: {str(e)}")
            # Fallback to basic keyword extraction
            return {
                "keywords": self._generate_basic_keywords(job_description),
                "success": True
            }
    
    def _generate_basic_keywords(self, job_description):
        """Fallback method for basic keyword extraction using regex"""
        text = job_description.lower()
        
        # Common skill patterns
        tech_skills = re.findall(r'\b(?:python|java|javascript|react|angular|vue|node|django|flask|sql|nosql|mongodb|postgresql|aws|azure|gcp|docker|kubernetes|git|ci/cd|agile|scrum|rest|api|microservices|machine learning|ai|data science|devops|cloud|frontend|backend|fullstack)\b', text, re.IGNORECASE)
        
        # Experience patterns
        experience = re.findall(r'\b\d+\+?\s*(?:years?|yrs?)\b', text, re.IGNORECASE)
        
        # Education patterns  
        education = re.findall(r'\b(?:bachelor|master|phd|degree|b\.?s\.?|m\.?s\.?|b\.?tech|m\.?tech|mba)\b', text, re.IGNORECASE)
        
        result = "📋 KEYWORDS EXTRACTED FROM JOB DESCRIPTION\n\n"
        
        if tech_skills:
            result += "🎯 Technical Skills Found:\n"
            result += "• " + "\n• ".join(set(tech_skills)) + "\n\n"
        
        if experience:
            result += "💼 Experience Requirements:\n"
            result += "• " + "\n• ".join(set(experience)) + "\n\n"
        
        if education:
            result += "🎓 Education Keywords:\n"
            result += "• " + "\n• ".join(set(education)) + "\n\n"
        
        result += "💡 RECOMMENDATION:\n"
        result += "For a more comprehensive keyword analysis, please provide a detailed job description including:\n"
        result += "• Required technical skills and tools\n"
        result += "• Years of experience needed\n"
        result += "• Educational qualifications\n"
        result += "• Key responsibilities\n"
        result += "• Soft skills required\n"
        
        return result