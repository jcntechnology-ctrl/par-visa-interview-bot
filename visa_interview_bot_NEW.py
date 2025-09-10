import os
import json
import random
import re
from datetime import datetime
from typing import Dict, List, Optional, Any
import PyPDF2
from dataclasses import dataclass, asdict
import streamlit as st

@dataclass
class ApplicantInfo:
    """Data class to store applicant information extracted from visa forms"""
    name: str = ""
    nationality: str = ""
    destination_country: str = ""
    purpose_of_travel: str = ""
    intended_length_of_stay: str = ""
    employer: str = ""
    job_title: str = ""
    education: str = ""
    previous_travel: str = ""
    sponsor_info: str = ""
    financial_support: str = ""
    marital_status: str = ""
    family_in_destination: str = ""
    
    def to_dict(self) -> Dict[str, str]:
        return asdict(self)

class VisaFormParser:
    """Parser for visa application forms (DS-160, etc.)"""
    
    def __init__(self):
        self.keywords = {
            'name': ['name', 'full name', 'given name', 'surname', 'family name'],
            'nationality': ['nationality', 'country of citizenship', 'passport country'],
            'destination_country': ['destination', 'country of destination', 'traveling to', 'visiting'],
            'purpose_of_travel': ['purpose of trip', 'purpose of travel', 'reason for travel'],
            'intended_length_of_stay': ['intended length of stay', 'duration', 'how long'],
            'employer': ['employer', 'company', 'organization', 'work for'],
            'job_title': ['job title', 'position', 'occupation', 'profession'],
            'education': ['education', 'university', 'college', 'degree', 'school'],
            'previous_travel': ['previous travel', 'been to', 'visited', 'traveled before'],
            'sponsor_info': ['sponsor', 'petitioner', 'inviting'],
            'financial_support': ['financial', 'funding', 'pay for', 'support'],
            'marital_status': ['marital status', 'married', 'single', 'divorced'],
            'family_in_destination': ['family in', 'relatives', 'family members']
        }
    
    def extract_text_from_pdf(self, pdf_file) -> str:
        """Extract text from uploaded PDF file"""
        try:
            pdf_reader = PyPDF2.PdfReader(pdf_file)
            text = ""
            for page in pdf_reader.pages:
                text += page.extract_text() + "\n"
            return text.lower()
        except Exception as e:
            st.error(f"Error reading PDF: {str(e)}")
            return ""
    
    def parse_visa_form(self, pdf_file) -> ApplicantInfo:
        """Parse visa form and extract relevant information"""
        text = self.extract_text_from_pdf(pdf_file)
        applicant_info = ApplicantInfo()
        
        if not text:
            return applicant_info
        
        # Special handling for name extraction with multiple patterns
        name = self.extract_name(text)
        if name:
            applicant_info.name = name
        
        # Extract other information based on keywords
        for field, keywords in self.keywords.items():
            if field == 'name':  # Skip name as we handled it specially
                continue
                
            for keyword in keywords:
                # Look for patterns like "keyword: value" or "keyword value"
                patterns = [
                    rf"{keyword}:?\s*([^\n\r]{5,50})",
                    rf"{keyword}\s+([A-Za-z\s]{3,30})",
                ]
                
                for pattern in patterns:
                    matches = re.findall(pattern, text, re.IGNORECASE)
                    if matches:
                        value = matches[0].strip()
                        if len(value) > 3:  # Basic validation
                            setattr(applicant_info, field, value)
                            break
                if getattr(applicant_info, field):
                    break
        
        return applicant_info
    
    def extract_name(self, text: str) -> str:
        """Special function to extract name from visa form with multiple patterns"""
        name_patterns = [
            # Pattern 1: Full Name: John Doe
            r"full name:?\s*([A-Za-z\s]{2,50})",
            
            # Pattern 2: Name: John Doe
            r"(?:^|\n)name:?\s*([A-Za-z\s]{2,50})",
            
            # Pattern 3: Given Name: John, Family Name: Doe
            r"given name:?\s*([A-Za-z\s]{2,30}).*?family name:?\s*([A-Za-z\s]{2,30})",
            r"given name:?\s*([A-Za-z\s]{2,30}).*?surname:?\s*([A-Za-z\s]{2,30})",
            
            # Pattern 4: First Name: John, Last Name: Doe
            r"first name:?\s*([A-Za-z\s]{2,30}).*?last name:?\s*([A-Za-z\s]{2,30})",
            
            # Pattern 5: Surname: Doe, Given Names: John
            r"surname:?\s*([A-Za-z\s]{2,30}).*?given names?:?\s*([A-Za-z\s]{2,30})",
            
            # Pattern 6: Look for name in specific DS-160 sections
            r"1\.1.*?full name.*?([A-Za-z\s]{2,50})",
            
            # Pattern 7: Applicant name patterns
            r"applicant.*?name:?\s*([A-Za-z\s]{2,50})",
            r"name of applicant:?\s*([A-Za-z\s]{2,50})",
            
            # Pattern 8: Simple name after colon
            r":\s*([A-Z][a-z]+\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)",
        ]
        
        for pattern in name_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE | re.DOTALL)
            if matches:
                if isinstance(matches[0], tuple):
                    # For patterns that capture first and last name separately
                    if len(matches[0]) == 2:
                        first_name, last_name = matches[0]
                        if pattern.startswith(r"surname"):
                            # If pattern starts with surname, swap the order
                            full_name = f"{last_name.strip()} {first_name.strip()}"
                        else:
                            full_name = f"{first_name.strip()} {last_name.strip()}"
                        
                        # Validate the name
                        if self.validate_name(full_name):
                            return full_name.title()
                else:
                    # For patterns that capture full name
                    full_name = matches[0].strip()
                    if self.validate_name(full_name):
                        return full_name.title()
        
        return ""
    
    def validate_name(self, name: str) -> bool:
        """Validate if extracted text looks like a real name"""
        if not name or len(name) < 2:
            return False
        
        # Remove extra spaces
        name = ' '.join(name.split())
        
        # Check if it's too long (probably not a name)
        if len(name) > 50:
            return False
        
        # Check if it contains only letters and spaces
        if not re.match(r'^[A-Za-z\s]+$', name):
            return False
        
        # Check if it has at least one space (first + last name)
        if ' ' not in name.strip():
            return False
        
        # Check if it doesn't contain common non-name words
        non_name_words = ['form', 'application', 'visa', 'page', 'section', 'field', 'date', 'place', 'country', 'address', 'phone', 'email']
        name_lower = name.lower()
        for word in non_name_words:
            if word in name_lower:
                return False
        
        # Check if words are reasonable length
        words = name.split()
        for word in words:
            if len(word) < 2 or len(word) > 20:
                return False
        
        return True

class QuestionBank:
    """Question bank for visa interview preparation"""
    
    def __init__(self):
        # US Questions
        self.us_general_questions = [
            "What is the purpose of your trip to the United States?",
            "How long do you plan to stay in the US?",
            "Who is paying for your trip?",
            "What is your current occupation?",
            "Where do you work and what do you do there?",
            "Have you been to the United States before?",
            "Do you have any relatives in the United States?",
            "What ties do you have to your home country?",
            "How do you plan to fund your stay in the US?",
            "Where will you be staying in the United States?"
        ]
        
        self.us_business_questions = [
            "What type of business will you conduct in the US?",
            "Who are you meeting with and what companies?",
            "How long have you been with your current employer?",
            "What is your role and responsibility at work?",
            "Who is sponsoring your business trip?",
            "Have you attended business meetings in the US before?",
            "What will you accomplish during this business visit?"
        ]
        
        self.us_tourist_questions = [
            "What places do you plan to visit in the United States?",
            "Have you made hotel reservations?",
            "Do you have a detailed itinerary of your trip?",
            "Who are you traveling with?",
            "How did you decide to visit the United States?",
            "What attracts you to these particular destinations?",
            "How much money are you bringing for your trip?"
        ]
        
        self.us_student_questions = [
            "What will you study in the United States?",
            "Which university/college will you attend?",
            "Why did you choose this particular school?",
            "How will you pay for your education and living expenses?",
            "What are your plans after completing your studies?",
            "Why didn't you choose to study in your home country?",
            "Do you have family or friends in the United States?"
        ]
        
        # Canada Questions
        self.canada_general_questions = [
            "What is the purpose of your visit to Canada?",
            "How long do you intend to stay in Canada?",
            "Do you have any relatives or friends in Canada?",
            "What is your current occupation and income?",
            "How will you support yourself financially during your stay?",
            "Have you visited Canada before?",
            "What ties do you have to your home country that will ensure your return?",
            "Where will you be staying in Canada?",
            "Do you have travel insurance for your trip?",
            "How much money are you bringing to Canada?"
        ]
        
        self.canada_business_questions = [
            "What business activities will you conduct in Canada?",
            "Which Canadian companies or organizations will you meet with?",
            "How long have you been in your current position?",
            "Who is paying for your business trip to Canada?",
            "Do you have an invitation letter from the Canadian company?",
            "What specific business outcomes do you expect from this trip?",
            "Have you done business with Canadian companies before?"
        ]
        
        self.canada_tourist_questions = [
            "Which cities or provinces do you plan to visit in Canada?",
            "What Canadian attractions or activities interest you most?",
            "Have you booked accommodation for your entire stay?",
            "Who are you traveling with to Canada?",
            "What is your travel itinerary while in Canada?",
            "Why did you choose Canada as your vacation destination?",
            "How did you learn about the places you want to visit?"
        ]
        
        self.canada_student_questions = [
            "Which Canadian institution will you attend?",
            "What program will you study in Canada?",
            "Why did you choose to study in Canada?",
            "How will you pay for your tuition and living expenses?",
            "Do you have a study permit?",
            "What are your career plans after graduation?",
            "Why didn't you choose a similar program in your home country?"
        ]
        
        # Serbia Questions  
        self.serbia_general_questions = [
            "What is the purpose of your visit to Serbia?",
            "How long do you plan to stay in Serbia?",
            "Do you have family or friends in Serbia?",
            "What is your occupation and monthly income?",
            "How will you finance your stay in Serbia?",
            "Have you been to Serbia or the Balkans before?",
            "What connections do you have to your home country?",
            "Where will you be accommodated in Serbia?",
            "Do you speak Serbian or any Slavic languages?",
            "What do you know about Serbian culture and history?"
        ]
        
        self.serbia_business_questions = [
            "What type of business will you conduct in Serbia?",
            "Which Serbian companies or partners will you work with?",
            "How long have you been with your current company?",
            "Who is financing your business trip to Serbia?",
            "Do you have business contacts or partners in Serbia?",
            "What business opportunities are you exploring in Serbia?",
            "Have you researched the Serbian business environment?"
        ]
        
        self.serbia_tourist_questions = [
            "Which Serbian cities or regions do you want to visit?",
            "What attracts you to Serbia as a tourist destination?",
            "Have you made reservations for accommodation?",
            "Are you traveling alone or with companions?",
            "What Serbian cultural sites or events interest you?",
            "How did you decide to visit Serbia?",
            "Do you plan to visit other Balkan countries during this trip?"
        ]
        
        self.serbia_student_questions = [
            "Which Serbian university or school will you attend?",
            "What will you study in Serbia?",
            "Why did you choose Serbia for your education?",
            "How will you cover your tuition and living costs?",
            "Do you have acceptance letters from Serbian institutions?",
            "What are your plans after completing your studies in Serbia?",
            "How familiar are you with the Serbian education system?"
        ]
        
        self.follow_up_questions = [
            "Can you provide more details about that?",
            "How can you prove that?",
            "What documentation do you have to support this?",
            "Why should I believe you?",
            "How does this relate to your purpose of travel?",
            "What would you do if your visa is denied?",
            "How do I know you will return to your home country?"
        ]
    
    def get_questions_by_country_and_type(self, country: str, purpose: str):
        """Get questions based on destination country and travel purpose"""
        country = country.lower()
        purpose = purpose.lower()
        
        if country == "usa" or country == "united states":
            if 'business' in purpose or 'work' in purpose:
                return self.us_general_questions + self.us_business_questions
            elif 'tourist' in purpose or 'vacation' in purpose or 'visit' in purpose:
                return self.us_general_questions + self.us_tourist_questions
            elif 'study' in purpose or 'student' in purpose or 'education' in purpose:
                return self.us_general_questions + self.us_student_questions
            else:
                return self.us_general_questions
                
        elif country == "canada":
            if 'business' in purpose or 'work' in purpose:
                return self.canada_general_questions + self.canada_business_questions
            elif 'tourist' in purpose or 'vacation' in purpose or 'visit' in purpose:
                return self.canada_general_questions + self.canada_tourist_questions
            elif 'study' in purpose or 'student' in purpose or 'education' in purpose:
                return self.canada_general_questions + self.canada_student_questions
            else:
                return self.canada_general_questions
                
        elif country == "serbia":
            if 'business' in purpose or 'work' in purpose:
                return self.serbia_general_questions + self.serbia_business_questions
            elif 'tourist' in purpose or 'vacation' in purpose or 'visit' in purpose:
                return self.serbia_general_questions + self.serbia_tourist_questions
            elif 'study' in purpose or 'student' in purpose or 'education' in purpose:
                return self.serbia_general_questions + self.serbia_student_questions
            else:
                return self.serbia_general_questions
        
        # Default to US questions if country not recognized
        return self.us_general_questions

class InterviewBot:
    """Main chatbot class for visa interview preparation"""
    
    def __init__(self):
        self.parser = VisaFormParser()
        self.question_bank = QuestionBank()
        self.current_session = {
            'applicant_info': None,
            'questions_asked': [],
            'current_question': None,
            'question_count': 0,
            'session_started': False,
            'interview_type': 'general',
            'destination_country': 'USA'
        }
    
    def initialize_session(self, applicant_info: ApplicantInfo):
        """Initialize interview session with applicant information"""
        self.current_session['applicant_info'] = applicant_info
        self.current_session['questions_asked'] = []
        self.current_session['question_count'] = 0
        self.current_session['session_started'] = True
        
        # Determine interview type based on purpose
        purpose = applicant_info.purpose_of_travel.lower()
        if 'business' in purpose or 'work' in purpose:
            self.current_session['interview_type'] = 'business'
        elif 'tourist' in purpose or 'vacation' in purpose or 'visit' in purpose:
            self.current_session['interview_type'] = 'tourist'
        elif 'study' in purpose or 'student' in purpose or 'education' in purpose:
            self.current_session['interview_type'] = 'student'
        else:
            self.current_session['interview_type'] = 'general'
        
        # Store destination country
        self.current_session['destination_country'] = applicant_info.destination_country or "USA"
    
    def get_next_question(self) -> str:
        """Generate next interview question based on applicant info and previous responses"""
        if not self.current_session['session_started']:
            return "Please upload your visa application form first to start the interview preparation."
        
        # Get destination country and purpose
        country = self.current_session.get('destination_country', 'USA')
        purpose = self.current_session['interview_type']
        
        # Get appropriate questions for the country and purpose
        questions = self.question_bank.get_questions_by_country_and_type(country, purpose)
        
        # Filter out already asked questions
        available_questions = [q for q in questions if q not in self.current_session['questions_asked']]
        
        if not available_questions:
            return f"We have covered all the basic questions for {country} visa interview. Would you like to practice follow-up questions or start over?"
        
        # Select question (could be random or based on applicant info)
        question = random.choice(available_questions)
        
        # Personalize question if possible
        question = self.personalize_question(question, country)
        
        self.current_session['current_question'] = question
        self.current_session['questions_asked'].append(question)
        self.current_session['question_count'] += 1
        
        return question
    
    def personalize_question(self, question: str, country: str) -> str:
        """Personalize question based on applicant information"""
        if not self.current_session['applicant_info']:
            return question
        
        info = self.current_session['applicant_info']
        
        # Replace generic terms with specific information
        replacements = {
            'your trip': f'your {info.purpose_of_travel} trip' if info.purpose_of_travel else 'your trip',
            'your current occupation': f'your role as {info.job_title}' if info.job_title else 'your current occupation',
            'your employer': info.employer if info.employer else 'your employer'
        }
        
        # Replace generic country references with specific country
        country_replacements = {
            'United States': country,
            'US': country,
            'Canada': country,
            'Serbia': country
        }
        
        for generic, specific in replacements.items():
            question = question.replace(generic, specific)
            
        # Only replace if question contains generic country reference and we have a specific country
        if country and country.upper() != "USA":
            for generic_country, _ in country_replacements.items():
                if generic_country in question:
                    question = question.replace(generic_country, country)
        
        return question
    
    def provide_feedback(self, user_response: str) -> str:
        """Provide feedback on user's response"""
        feedback = []
        
        # Basic feedback based on response length and content
        if len(user_response.split()) < 3:
            feedback.append("⚠️ Your answer is quite brief. Try to provide more detailed explanations.")
        
        if len(user_response.split()) > 100:
            feedback.append("💡 Keep your answers concise and to the point. Long answers might confuse the interviewer.")
        
        # Check for specific keywords that might indicate good or problematic responses
        positive_indicators = ['because', 'therefore', 'specifically', 'evidence', 'documentation']
        negative_indicators = ['maybe', 'i think', 'probably', 'not sure', 'i guess']
        
        positive_count = sum(1 for word in positive_indicators if word in user_response.lower())
        negative_count = sum(1 for word in negative_indicators if word in user_response.lower())
        
        if positive_count > negative_count:
            feedback.append("✅ Good! Your answer sounds confident and specific.")
        elif negative_count > 0:
            feedback.append("⚠️ Try to sound more confident. Avoid phrases like 'I think' or 'maybe'.")
        
        # General tips
        tips = [
            "💡 Remember to maintain eye contact and speak clearly.",
            "💡 Be honest and consistent with your visa application form.",
            "💡 Have supporting documents ready to show if asked.",
            "💡 Keep your answers brief but complete."
        ]
        
        if feedback:
            return "\n".join(feedback) + "\n\n" + random.choice(tips)
        else:
            return "✅ Good response! " + random.choice(tips)

def main():
    """Main Streamlit application"""
    st.set_page_config(
        page_title="PAR - Visa Interview Preparation Assistant",
        page_icon="🛂",
        layout="wide"
    )
    
    # Company Header with Logo
    col1, col2, col3 = st.columns([1, 2, 1])
    
    with col2:
        # Display actual PAR company logo
        try:
            # Try to display the uploaded logo
            logo_bytes = None
            
            # Check if logo file exists in the current directory
            import os
            logo_files = ['par_logo.png', 'par_logo.jpg', 'par_logo.jpeg', 'logo.png', 'logo.jpg']
            
            for logo_file in logo_files:
                if os.path.exists(logo_file):
                    with open(logo_file, 'rb') as f:
                        logo_bytes = f.read()
                    break
            
            if logo_bytes:
                st.image(logo_bytes, width=300)
            else:
                # If no logo file found, try to use the uploaded document
                # You can manually save the logo and reference it here
                st.markdown("""
                <div style="text-align: center; padding: 20px;">
                    <div style="background: linear-gradient(45deg, #3e4a6b, #5a6b8a); 
                                color: white; 
                                padding: 30px; 
                                border-radius: 10px; 
                                font-size: 48px; 
                                font-weight: bold; 
                                letter-spacing: 8px;
                                box-shadow: 0 4px 8px rgba(0,0,0,0.2);">
                        PAR®
                    </div>
                    <p style="color: #666; font-size: 12px; margin-top: 10px;">
                        To display your actual logo, save it as 'par_logo.png' in the same folder as this script
                    </p>
                </div>
                """, unsafe_allow_html=True)
                
        except Exception as e:
            # Fallback to styled text logo
            st.markdown("""
            <div style="text-align: center; padding: 20px;">
                <div style="background: linear-gradient(45deg, #3e4a6b, #5a6b8a); 
                            color: white; 
                            padding: 30px; 
                            border-radius: 10px; 
                            font-size: 48px; 
                            font-weight: bold; 
                            letter-spacing: 8px;
                            box-shadow: 0 4px 8px rgba(0,0,0,0.2);">
                    PAR®
                </div>
            </div>
            """, unsafe_allow_html=True)
    
    st.markdown("<br>", unsafe_allow_html=True)
    st.title("🛂 Visa Interview Preparation Assistant")
    st.markdown("**Powered by PAR** | Upload your visa application form and practice for your visa interview!")
    
    # Initialize session state
    if 'bot' not in st.session_state:
        st.session_state.bot = InterviewBot()
    
    if 'chat_history' not in st.session_state:
        st.session_state.chat_history = []
    
    if 'interview_started' not in st.session_state:
        st.session_state.interview_started = False
    
    # Sidebar for file upload and applicant info
    with st.sidebar:
        # PAR Logo in sidebar
        try:
            # Try to display the uploaded logo
            logo_bytes = None
            
            # Check if logo file exists in the current directory
            import os
            logo_files = ['par_logo.png', 'par_logo.jpg', 'par_logo.jpeg', 'logo.png', 'logo.jpg']
            
            for logo_file in logo_files:
                if os.path.exists(logo_file):
                    with open(logo_file, 'rb') as f:
                        logo_bytes = f.read()
                    break
            
            if logo_bytes:
                st.image(logo_bytes, width=200)
            else:
                # Fallback styled logo for sidebar
                st.markdown("""
                <div style="text-align: center; margin-bottom: 20px;">
                    <div style="background: linear-gradient(45deg, #3e4a6b, #5a6b8a); 
                                color: white; 
                                padding: 15px; 
                                border-radius: 8px; 
                                font-size: 20px; 
                                font-weight: bold; 
                                letter-spacing: 3px;
                                box-shadow: 0 2px 4px rgba(0,0,0,0.2);">
                        PAR®
                    </div>
                </div>
                """, unsafe_allow_html=True)
                
        except Exception as e:
            # Simple fallback
            st.markdown("""
            <div style="text-align: center; margin-bottom: 20px;">
                <div style="background: linear-gradient(45deg, #3e4a6b, #5a6b8a); 
                            color: white; 
                            padding: 15px; 
                            border-radius: 8px; 
                            font-size: 20px; 
                            font-weight: bold; 
                            letter-spacing: 3px;">
                    PAR®
                </div>
            </div>
            """, unsafe_allow_html=True)
        
        st.header("📋 Setup")
        
        uploaded_file = st.file_uploader(
            "Upload Visa Application Form (PDF)",
            type=['pdf'],
            help="Upload your completed visa application form (DS-160 for USA, or equivalent for other countries) to personalize the interview questions"
        )
        
        # Country selection
        st.subheader("🌍 Select Destination Country")
        selected_country = st.selectbox(
            "Which country are you applying for?",
            ["USA", "Canada", "Serbia"],
            index=0
        )
        
        if uploaded_file is not None:
            if st.button("Process Visa Application Form"):
                with st.spinner("Processing your visa application form..."):
                    applicant_info = st.session_state.bot.parser.parse_visa_form(uploaded_file)
                    applicant_info.destination_country = selected_country
                    st.session_state.bot.initialize_session(applicant_info)
                    
                    # Show welcome message with name if extracted
                    if applicant_info.name:
                        st.success(f"Welcome {applicant_info.name}! Visa application form processed successfully for {selected_country}!")
                    else:
                        st.success(f"Visa application form processed successfully for {selected_country}!")
                    
                    # Display extracted information
                    st.subheader("📊 Extracted Information")
                    info_dict = applicant_info.to_dict()
                    
                    # Highlight name if found
                    for key, value in info_dict.items():
                        if value:
                            if key == 'name':
                                st.markdown(f"**👤 {key.replace('_', ' ').title()}:** {value}")
                            else:
                                st.text(f"{key.replace('_', ' ').title()}: {value}")
                    
                    # If no name found, suggest manual entry
                    if not applicant_info.name:
                        st.warning("⚠️ Could not extract name automatically. You can continue without it, or manually tell the system your name during the interview.")
        
        st.markdown("---")
        
        if st.session_state.bot.current_session['session_started']:
            st.subheader("📈 Session Progress")
            st.metric("Questions Practiced", st.session_state.bot.current_session['question_count'])
            st.metric("Interview Type", st.session_state.bot.current_session['interview_type'].title())
            st.metric("Destination Country", st.session_state.bot.current_session.get('destination_country', 'USA'))
            
            if st.button("🔄 Start New Session"):
                st.session_state.bot.current_session = {
                    'applicant_info': None,
                    'questions_asked': [],
                    'current_question': None,
                    'question_count': 0,
                    'session_started': False,
                    'interview_type': 'general',
                    'destination_country': 'USA'
                }
                st.session_state.chat_history = []
                st.session_state.interview_started = False
                st.rerun()
    
    # Main chat interface
    st.header("💬 Interview Practice")
    
    # Display tips at the top in an expandable section
    with st.expander("💡 Interview Tips & Required Documents", expanded=False):
        col_tips, col_docs = st.columns(2)
        
        with col_tips:
            st.subheader("📝 Interview Tips")
            tips = [
                "**Be Confident**: Speak clearly and maintain eye contact",
                "**Be Consistent**: Your answers should match your visa form",
                "**Be Prepared**: Have all required documents ready",
                "**Be Honest**: Always tell the truth",
                "**Be Specific**: Provide concrete examples when possible",
                "**Stay Calm**: Take a moment to think before answering"
            ]
            
            for tip in tips:
                st.markdown(f"• {tip}")
        
        with col_docs:
            st.subheader("📚 Required Documents by Country")
            
            # Get current destination country
            current_country = "USA"
            if (st.session_state.bot.current_session['session_started'] and 
                st.session_state.bot.current_session.get('destination_country')):
                current_country = st.session_state.bot.current_session['destination_country']
            
            if current_country == "USA":
                documents = [
                    "Passport",
                    "DS-160 confirmation",
                    "Interview appointment letter",
                    "Financial documents",
                    "Employment letter",
                    "Travel itinerary",
                    "Hotel reservations",
                    "Invitation letters (if applicable)"
                ]
            elif current_country == "Canada":
                documents = [
                    "Passport",
                    "Visa application form",
                    "Letter of invitation (if applicable)",
                    "Proof of financial support",
                    "Employment letter",
                    "Travel itinerary",
                    "Hotel reservations",
                    "Travel insurance",
                    "Purpose of visit documents"
                ]
            elif current_country == "Serbia":
                documents = [
                    "Passport",
                    "Visa application form",
                    "Passport photos",
                    "Proof of accommodation",
                    "Financial means proof",
                    "Travel insurance",
                    "Employment certificate",
                    "Invitation letter (if applicable)",
                    "Round-trip flight tickets"
                ]
            else:
                documents = [
                    "Passport",
                    "Visa application form",
                    "Supporting documents",
                    "Financial proof",
                    "Travel itinerary"
                ]
            
            for doc in documents:
                st.markdown(f"• {doc}")
    
    # Display chat history
    chat_container = st.container()
    with chat_container:
        for i, (role, message) in enumerate(st.session_state.chat_history):
            if role == "interviewer":
                st.chat_message("assistant", avatar="👨‍💼").write(message)
            else:
                st.chat_message("user", avatar="👤").write(message)
    
    # Start interview button
    if not st.session_state.interview_started and st.session_state.bot.current_session['session_started']:
        # Display personalized welcome message
        applicant_info = st.session_state.bot.current_session['applicant_info']
        country = st.session_state.bot.current_session.get('destination_country', 'USA')
        
        if applicant_info and applicant_info.name:
            welcome_msg = f"Ready to practice, {applicant_info.name}? Let's prepare for your {country} visa interview!"
        else:
            welcome_msg = f"Ready to start your {country} visa interview practice?"
        
        st.markdown(f"### {welcome_msg}")
        
        if st.button("🚀 Start Interview Practice", type="primary", use_container_width=True):
            question = st.session_state.bot.get_next_question()
            
            # Personalized greeting
            if applicant_info and applicant_info.name:
                greeting = f"Hello {applicant_info.name}, let's begin your {country} visa interview practice!"
            else:
                greeting = f"Let's begin your {country} visa interview practice!"
            
            st.session_state.chat_history.append(("interviewer", f"{greeting}\n\n**Question {st.session_state.bot.current_session['question_count']}:** {question}"))
            st.session_state.interview_started = True
            st.rerun()
    
    # Chat input
    if st.session_state.interview_started:
        user_input = st.chat_input("Type your answer here...")
        
        if user_input:
            # Add user response to chat
            st.session_state.chat_history.append(("user", user_input))
            
            # Get feedback
            feedback = st.session_state.bot.provide_feedback(user_input)
            
            # Get next question
            next_question = st.session_state.bot.get_next_question()
            
            # Add bot response
            bot_response = f"**Feedback:** {feedback}\n\n---\n\n**Question {st.session_state.bot.current_session['question_count']}:** {next_question}"
            st.session_state.chat_history.append(("interviewer", bot_response))
            
            st.rerun()

if __name__ == "__main__":
    main()