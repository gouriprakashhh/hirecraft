import google.generativeai as genai
from django.conf import settings
import json
import re

class GeminiService:
    def __init__(self):
        genai.configure(api_key=settings.GEMINI_API_KEY)
        # Updated model name - use gemini-1.5-flash or gemini-1.5-pro
        self.model = genai.GenerativeModel('gemini-1.5-flash')

    def analyze_resume(self, resume_text, job_description=None):
        """
        Comprehensive resume analysis using Gemini AI
        """
        if job_description:
            prompt = f"""
            Analyze the following resume against the job description and provide a detailed ATS (Applicant Tracking System) assessment in JSON format.
            
            Resume Text:
            {resume_text}
            
            Job Description:
            {job_description}
            
            Please provide the analysis in the following JSON structure:
            {{
                "ats_score": 85,
                "formatting_score": 90,
                "content_score": 80,
                "keyword_score": 75,
                "job_match_percentage": 85,
                "contact_info": {{
                    "name": "extracted name",
                    "email": "extracted email",
                    "phone": "extracted phone",
                    "location": "extracted location",
                    "linkedin": "linkedin url if available"
                }},
                "skills": {{
                    "technical": ["skill1", "skill2"],
                    "soft": ["skill1", "skill2"],
                    "tools": ["tool1", "tool2"]
                }},
                "experience": [
                    {{"title": "Job Title", "company": "Company", "duration": "2020-2023", "achievements": ["achievement1"]}}
                ],
                "education": [
                    {{"degree": "Bachelor's", "field": "Computer Science", "institution": "University", "year": "2020"}}
                ],
                "certifications": ["cert1", "cert2"],
                "keywords_found": ["keyword1", "keyword2"],
                "keywords_missing": ["keyword3", "keyword4"],
                "strengths": ["strength1", "strength2", "strength3"],
                "weaknesses": ["weakness1", "weakness2", "weakness3"],
                "suggestions": [
                    {{"category": "Content", "priority": "High", "suggestion": "Add quantifiable achievements"}},
                    {{"category": "Keywords", "priority": "Medium", "suggestion": "Include more industry keywords"}}
                ],
                "summary": "Brief overall assessment of the resume quality and fit for the job",
                "recommended_improvements": ["improvement1", "improvement2"]
            }}
            
            Scoring Guidelines:
            - ATS Score (0-100): Overall ATS compatibility
            - Formatting Score: Resume structure, readability, ATS-friendly format
            - Content Score: Quality of experience, achievements, and descriptions
            - Keyword Score: Presence of relevant job-specific keywords
            - Job Match: How well resume matches the job description
            
            Be thorough, specific, and provide actionable feedback.
            """
        else:
            prompt = f"""
            Analyze the following resume and provide a detailed ATS (Applicant Tracking System) assessment in JSON format.
            
            Resume Text:
            {resume_text}
            
            Please provide the analysis in the following JSON structure:
            {{
                "ats_score": 85,
                "formatting_score": 90,
                "content_score": 80,
                "keyword_score": 75,
                "contact_info": {{
                    "name": "extracted name",
                    "email": "extracted email",
                    "phone": "extracted phone",
                    "location": "extracted location",
                    "linkedin": "linkedin url if available"
                }},
                "skills": {{
                    "technical": ["skill1", "skill2"],
                    "soft": ["skill1", "skill2"],
                    "tools": ["tool1", "tool2"]
                }},
                "experience": [
                    {{"title": "Job Title", "company": "Company", "duration": "2020-2023", "achievements": ["achievement1"]}}
                ],
                "education": [
                    {{"degree": "Bachelor's", "field": "Computer Science", "institution": "University", "year": "2020"}}
                ],
                "certifications": ["cert1", "cert2"],
                "keywords_found": ["keyword1", "keyword2"],
                "keywords_missing": ["keyword3", "keyword4"],
                "strengths": ["strength1", "strength2", "strength3"],
                "weaknesses": ["weakness1", "weakness2", "weakness3"],
                "suggestions": [
                    {{"category": "Content", "priority": "High", "suggestion": "Add quantifiable achievements"}},
                    {{"category": "Keywords", "priority": "Medium", "suggestion": "Include more industry keywords"}}
                ],
                "summary": "Brief overall assessment of the resume quality",
                "recommended_improvements": ["improvement1", "improvement2"]
            }}
            
            Scoring Guidelines:
            - ATS Score (0-100): Overall ATS compatibility
            - Formatting Score: Resume structure, readability, ATS-friendly format
            - Content Score: Quality of experience, achievements, and descriptions
            - Keyword Score: Presence of relevant industry keywords
            
            Be thorough, specific, and provide actionable feedback.
            """
        
        try:
            response = self.model.generate_content(prompt)
            result_text = response.text
            
            # Clean the response text
            result_text = result_text.strip()
            if result_text.startswith('```json'):
                result_text = result_text[7:]
            if result_text.startswith('```'):
                result_text = result_text[3:]
            if result_text.endswith('```'):
                result_text = result_text[:-3]
            result_text = result_text.strip()
            
            # Extract JSON from response
            json_match = re.search(r'\{.*\}', result_text, re.DOTALL)
            if json_match:
                result_json = json.loads(json_match.group())
                
                # Ensure all required fields are present with defaults
                result_json.setdefault('ats_score', 70)
                result_json.setdefault('formatting_score', 70)
                result_json.setdefault('content_score', 70)
                result_json.setdefault('keyword_score', 70)
                result_json.setdefault('contact_info', {})
                result_json.setdefault('skills', {})
                result_json.setdefault('experience', [])
                result_json.setdefault('education', [])
                result_json.setdefault('certifications', [])
                result_json.setdefault('keywords_found', [])
                result_json.setdefault('keywords_missing', [])
                result_json.setdefault('strengths', [])
                result_json.setdefault('weaknesses', [])
                result_json.setdefault('suggestions', [])
                result_json.setdefault('summary', 'Resume analyzed successfully')
                result_json.setdefault('recommended_improvements', [])
                
                return result_json
            else:
                # Fallback parsing
                return self._parse_text_response(result_text)
                
        except Exception as e:
            print(f"Gemini API Error: {str(e)}")
            raise Exception(f"Gemini API Error: {str(e)}")

    def match_resume_to_job(self, resume_text, job_description):
        """
        Match resume against job description
        """
        prompt = f"""
        Analyze how well this resume matches the job description and provide a detailed match analysis in JSON format.
        
        Resume:
        {resume_text}
        
        Job Description:
        {job_description}
        
        Provide the analysis in the following JSON structure:
        {{
            "match_score": 85,
            "matched_skills": ["skill1", "skill2"],
            "missing_skills": ["skill3", "skill4"],
            "experience_match": "Exceeds requirements",
            "fit_analysis": "Detailed analysis of candidate fit",
            "recommendations": ["recommendation1", "recommendation2"],
            "key_strengths": ["strength1", "strength2"],
            "areas_to_improve": ["area1", "area2"]
        }}
        
        Match score should be 0-100 based on overall fit.
        """
        
        try:
            response = self.model.generate_content(prompt)
            result_text = response.text
            
            # Clean the response
            result_text = result_text.strip()
            if result_text.startswith('```json'):
                result_text = result_text[7:]
            if result_text.startswith('```'):
                result_text = result_text[3:]
            if result_text.endswith('```'):
                result_text = result_text[:-3]
            result_text = result_text.strip()
            
            json_match = re.search(r'\{.*\}', result_text, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            else:
                return self._parse_match_response(result_text)
                
        except Exception as e:
            raise Exception(f"Gemini API Error: {str(e)}")

    def generate_cover_letter(self, resume_text, job_description):
        """
        Generate a professional cover letter based on resume and job description
        """
        prompt = f"""
        Generate a professional cover letter based on the following resume and job description.
        
        Resume:
        {resume_text}
        
        Job Description:
        {job_description}
        
        Create a compelling, personalized cover letter that:
        1. Highlights relevant experience and skills from the resume
        2. Addresses key requirements from the job description
        3. Shows enthusiasm for the role
        4. Is professional and well-structured
        5. Is 3-4 paragraphs long
        
        Return the cover letter as plain text (not JSON).
        """
        
        try:
            response = self.model.generate_content(prompt)
            return {
                "cover_letter": response.text.strip(),
                "success": True
            }
        except Exception as e:
            raise Exception(f"Gemini API Error: {str(e)}")

    def suggest_keywords(self, job_description):
        """
        Suggest keywords for a job description
        """
        prompt = f"""
        Extract and suggest important keywords from this job description that should be included in a resume.
        
        Job Description:
        {job_description}
        
        Provide the keywords in JSON format:
        {{
            "required_skills": ["skill1", "skill2"],
            "preferred_skills": ["skill1", "skill2"],
            "technical_keywords": ["keyword1", "keyword2"],
            "soft_skills": ["skill1", "skill2"],
            "industry_terms": ["term1", "term2"],
            "tools_technologies": ["tool1", "tool2"]
        }}
        """
        
        try:
            response = self.model.generate_content(prompt)
            result_text = response.text.strip()
            
            # Clean the response
            if result_text.startswith('```json'):
                result_text = result_text[7:]
            if result_text.startswith('```'):
                result_text = result_text[3:]
            if result_text.endswith('```'):
                result_text = result_text[:-3]
            result_text = result_text.strip()
            
            json_match = re.search(r'\{.*\}', result_text, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            else:
                return {"keywords": result_text.split('\n')}
        except Exception as e:
            raise Exception(f"Gemini API Error: {str(e)}")

    def generate_interview_questions(self, resume_text, job_title):
        """
        Generate tailored interview questions based on resume
        """
        prompt = f"""
        Based on the following resume and job title, generate 10 relevant interview questions.
        
        Job Title: {job_title}
        
        Resume:
        {resume_text}
        
        Provide questions in JSON format:
        {{
            "technical_questions": ["question1", "question2", "question3"],
            "behavioral_questions": ["question1", "question2", "question3"],
            "experience_questions": ["question1", "question2"],
            "situational_questions": ["question1", "question2"]
        }}
        """
        
        try:
            response = self.model.generate_content(prompt)
            result_text = response.text.strip()
            
            # Clean the response
            if result_text.startswith('```json'):
                result_text = result_text[7:]
            if result_text.startswith('```'):
                result_text = result_text[3:]
            if result_text.endswith('```'):
                result_text = result_text[:-3]
            result_text = result_text.strip()
            
            json_match = re.search(r'\{.*\}', result_text, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            else:
                return {"questions": result_text.split('\n')}
                
        except Exception as e:
            raise Exception(f"Gemini API Error: {str(e)}")

    def suggest_resume_improvements(self, resume_text):
        """
        Provide specific suggestions to improve the resume
        """
        prompt = f"""
        Analyze this resume and provide specific, actionable improvements in JSON format.
        
        Resume:
        {resume_text}
        
        Provide improvements in this structure:
        {{
            "formatting_improvements": ["improvement1", "improvement2"],
            "content_improvements": ["improvement1", "improvement2"],
            "skills_to_add": ["skill1", "skill2"],
            "keywords_to_include": ["keyword1", "keyword2"],
            "sections_to_enhance": ["section1", "section2"],
            "overall_recommendations": ["recommendation1", "recommendation2"]
        }}
        """
        
        try:
            response = self.model.generate_content(prompt)
            result_text = response.text.strip()
            
            # Clean the response
            if result_text.startswith('```json'):
                result_text = result_text[7:]
            if result_text.startswith('```'):
                result_text = result_text[3:]
            if result_text.endswith('```'):
                result_text = result_text[:-3]
            result_text = result_text.strip()
            
            json_match = re.search(r'\{.*\}', result_text, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            else:
                return {"recommendations": result_text.split('\n')}
                
        except Exception as e:
            raise Exception(f"Gemini API Error: {str(e)}")

    def extract_skills_from_job_description(self, job_description):
        """
        Extract required and preferred skills from job description
        """
        prompt = f"""
        Extract all required and preferred skills from this job description in JSON format.
        
        Job Description:
        {job_description}
        
        Format:
        {{
            "required_skills": ["skill1", "skill2"],
            "preferred_skills": ["skill1", "skill2"],
            "experience_level": "Junior/Mid/Senior",
            "key_responsibilities": ["responsibility1", "responsibility2"],
            "technical_requirements": ["requirement1", "requirement2"]
        }}
        """
        
        try:
            response = self.model.generate_content(prompt)
            result_text = response.text.strip()
            
            # Clean the response
            if result_text.startswith('```json'):
                result_text = result_text[7:]
            if result_text.startswith('```'):
                result_text = result_text[3:]
            if result_text.endswith('```'):
                result_text = result_text[:-3]
            result_text = result_text.strip()
            
            json_match = re.search(r'\{.*\}', result_text, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            else:
                return {"skills": result_text.split('\n')}
                
        except Exception as e:
            raise Exception(f"Gemini API Error: {str(e)}")

    def _parse_text_response(self, text):
        """Fallback parser for non-JSON responses"""
        return {
            "ats_score": 70,
            "formatting_score": 70,
            "content_score": 70,
            "keyword_score": 70,
            "contact_info": {},
            "skills": {"technical": [], "soft": [], "tools": []},
            "experience": [],
            "education": [],
            "certifications": [],
            "keywords_found": [],
            "keywords_missing": [],
            "strengths": ["Resume uploaded successfully"],
            "weaknesses": ["Unable to fully analyze resume structure"],
            "suggestions": [{"category": "General", "priority": "Medium", "suggestion": "Review resume formatting"}],
            "summary": text[:500] if text else "Resume analysis completed",
            "recommended_improvements": ["Ensure proper formatting", "Add quantifiable achievements"]
        }

    def _parse_match_response(self, text):
        """Fallback parser for match responses"""
        return {
            "match_score": 70,
            "matched_skills": [],
            "missing_skills": [],
            "fit_analysis": text[:500] if text else "Analysis completed",
            "recommendations": [],
            "key_strengths": [],
            "areas_to_improve": []
        }