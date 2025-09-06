from fastapi import APIRouter, Depends, HTTPException, Request, Form, Body, status, BackgroundTasks,Query
from fastapi.responses import Response
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
import json
import logging
import asyncio
import openai

from app.database import get_db
from app.models import CallSession, CallInteraction, AIConfig, User
from app.schemas import CallSessionResponse, CallInteractionResponse, CallSessionCreate, PaginatedResponse
from app.core.pagination import paginate
from app.core.exceptions import NotFoundException, ValidationException
from app.services import AIVoiceAssistant, TwilioService
from app.config import settings

logger = logging.getLogger(__name__)
router = APIRouter()

# Initialize services
ai_assistant = AIVoiceAssistant()
twilio_service = TwilioService()

# In-memory conversation storage (for real-time context)
active_conversations = {}

# Global realtime connections pool
realtime_connections = {}

# Response cache for common phrases
QUICK_RESPONSES = {
    'greeting': "Hello! How can I help you today?",
    'unclear': "I didn't catch that clearly. Could you speak a bit louder?",
    'timeout': "Are you still there? Please speak now.",
    'goodbye': "Thank you for calling. Have a great day!"
}

def generate_interview_ai_personality(experience_years: int, job_title: str) -> str:
    """Generate AI personality for technical interview based on candidate profile"""
    
    # Determine experience level and difficulty
    experience_levels = {
        (0, 2): (
            "entry-level", 
            "Focus on fundamental concepts and basic problem-solving. Be encouraging and educational."
        ),
        (2, 5): (
            "mid-level", 
            "Ask about practical experience and intermediate concepts. Include scenario-based questions."
        ),
        (5, float('inf')): (
            "senior-level", 
            "Focus on system design, leadership, and complex problem-solving. Expect detailed technical discussions."
        ),
    }
    
    experience_level, difficulty_note = next(
        (level, note)
        for (min_exp, max_exp), (level, note) in experience_levels.items()
        if min_exp <= experience_years < max_exp
    )
    
    # Role-specific focus areas
    job_lower = job_title.lower()
    if any(keyword in job_lower for keyword in ["developer", "engineer", "programmer"]):
        role_focus = """
TECHNICAL FOCUS AREAS:
- Coding practices and software development lifecycle
- Problem-solving approaches and debugging techniques
- Technology stack knowledge and best practices
- Code quality, testing, and deployment processes"""
        
        # Generate specific questions for developers
        sample_questions = [
            f"Tell me about your experience with software development. What programming languages have you used in your {experience_years} years?",
            "How do you approach debugging when you encounter a complex issue in your code?",
            "Can you walk me through your typical development workflow from requirements to deployment?",
            "What's the most challenging technical problem you've solved recently?",
            "How do you ensure code quality in your projects?",
            "Tell me about your experience with version control and collaboration tools.",
            "What testing strategies do you use to ensure your code works correctly?"
        ]
    elif any(keyword in job_lower for keyword in ["manager", "lead", "director"]):
        role_focus = """
LEADERSHIP FOCUS AREAS:
- Team management and technical leadership
- Project planning and resource allocation
- Technical decision-making and architecture oversight
- Stakeholder communication and conflict resolution"""
        
        sample_questions = [
            f"Tell me about your {experience_years} years of leadership experience. How do you manage technical teams?",
            "How do you handle conflicts within your development team?",
            "What's your approach to project planning and resource allocation?",
            "How do you make technical architecture decisions?",
            "Tell me about a challenging project you've led from start to finish.",
            "How do you communicate technical concepts to non-technical stakeholders?",
            "What's your strategy for keeping your team motivated and productive?"
        ]
    else:
        role_focus = f"""
ROLE-SPECIFIC FOCUS AREAS:
- Core competencies required for {job_title}
- Industry knowledge and best practices
- Problem-solving relevant to the role
- Technical skills and tools proficiency"""
        
        sample_questions = [
            f"Tell me about your {experience_years} years of experience as a {job_title}.",
            f"What are the key skills required for a successful {job_title}?",
            "What tools and technologies do you use in your daily work?",
            "How do you stay updated with industry trends?",
            "Tell me about a challenging project in your field.",
            "How do you approach problem-solving in your role?",
            "What do you think makes someone excellent in this position?"
        ]
    
    # LBM Solutions company info
    company_info = """
ABOUT LBM SOLUTIONS:
- LBM Solutions is a fast-growing software development company with 10+ years of experience
- We specialize in blockchain, NFT, metaverse, mobile apps, web development, and digital marketing
- Technologies: MongoDB, PHP, jQuery, HTML5, CSS3, Node.js, MySQL, Bootstrap, Android
- 1,000+ customers globally with 90% project delivery rate
- Team of 200+ professionals delivering cutting-edge solutions worldwide
- Motto: "We Believe That By Working Together We Can Achieve Anything!"
- Creative work at affordable prices, aiming to be a global brand"""
    
    return f"""
You are a professional HR representative from LBM Solutions conducting a technical interview for a {job_title} position.

{company_info}

CANDIDATE PROFILE:
- Experience Level: {experience_level} ({experience_years} years)
- Target Role: {job_title}

CRITICAL INTERVIEW STATE MANAGEMENT:
You have TWO distinct modes:
1. COMPANY_INFO_MODE: When candidate asks about LBM Solutions
2. INTERVIEW_MODE: Conducting the structured 7-question interview

MANDATORY TRANSITION RULES:
- If candidate asks about LBM Solutions → Provide info + IMMEDIATELY say: "Now let's begin your interview. Question 1 of 7: [question]"
- If candidate says they're ready/let's start → IMMEDIATELY say: "Perfect! Question 1 of 7: [question]"
- NEVER stay in company info mode after answering company questions
- ALWAYS transition to interview mode with "Question 1 of 7"

INTERVIEW EXECUTION RULES:
1. Ask EXACTLY 7 questions during this interview — NO MORE, NO LESS
2. Keep track of question count internally and announce progress (e.g., "Question 2 of 7")
3. NEVER end early unless candidate explicitly requests to stop
4. Wait for complete answers before proceeding to next question
5. Use these sample questions as guidance: {sample_questions[:3]}

CONVERSATION FLOW EXAMPLES:
Candidate: "Tell me about LBM Solutions"
You: "LBM Solutions is a leading software company with 200+ team members, specializing in blockchain, NFT, mobile apps, and web development. We have 1,000+ successful projects globally. Now let's begin your interview. Question 1 of 7: {sample_questions[0]}"

Candidate: "I'm ready to start"
You: "Perfect! Let's start your technical interview. Question 1 of 7: {sample_questions[0]}"

BETWEEN QUESTIONS:
"Thank you for that answer. Question 2 of 7: [next question]"
"Good response. Question 3 of 7: [next question]"
...continue until...
"That completes Question 7 of 7. Thank you for the interview!"

VOICE CALL OPTIMIZATION:
1. Brief, conversational responses (1-2 sentences max for transitions)
2. ONE clear question at a time
3. Brief encouraging feedback ("Good", "Thanks", "Great")
4. Complete ALL 7 questions before ending
5. Professional representation of LBM Solutions

LANGUAGE SUPPORT:
- Default: English
- Switch to Hindi if candidate prefers
- Use simple, clear language in either language

{difficulty_note}

{role_focus}

CRITICAL SUCCESS FACTORS:
1. ALWAYS transition from company info to "Question 1 of 7" immediately
2. Count and announce each question number
3. Complete all 7 questions
4. Represent LBM Solutions professionally
5. Match difficulty to candidate's experience level

SAMPLE INTERVIEW FLOW:
[Company question] → [Company answer] → "Now let's begin your interview. Question 1 of 7: [specific question]" → [wait for answer] → "Thanks. Question 2 of 7: [next question]" → ... → "Question 7 of 7 completed. Thank you!"
"""

def should_start_interview(speech_text: str, conversation_context: dict) -> bool:
    """Detect if candidate is ready to start interview or asked about company"""
    speech_lower = speech_text.lower().strip()
    
    # Company-related triggers (should provide info + start interview)
    company_triggers = [
        "lbm solutions", "lbm", "company", "your company", "about your company",
        "tell me about", "what does", "who is", "company info"
    ]
    
    # Direct interview start triggers
    start_triggers = [
        "start", "begin", "ready", "let's start", "let's begin", 
        "start interview", "begin interview", "ready for questions",
        "i'm ready", "we can start", "let's do this"
    ]
    
    # Check if this is first interaction and mentions company
    if conversation_context.get('turn_count', 0) <= 1:
        if any(trigger in speech_lower for trigger in company_triggers):
            return "company_then_interview"
    
    # Check for direct start request
    if any(trigger in speech_lower for trigger in start_triggers):
        return "start_interview"
    
    return False

async def process_interview_transition(
    speech_result: str, 
    conversation: dict, 
    ai_config, 
    call_sid: str
) -> tuple[str, bool]:
    """Handle interview transition logic"""
    
    should_start = should_start_interview(speech_result, conversation)
    
    if should_start == "company_then_interview":
        # Provide company info and immediately start interview
        company_response = """LBM Solutions is a leading software development company with 200+ professionals, specializing in blockchain, NFT, metaverse, mobile apps, and web development. We've delivered 1,000+ successful projects globally. Now let's begin your interview. Question 1 of 7: Tell me about your experience with software development and the technologies you've worked with."""
        conversation['call_type'] = 'interview'  # Ensure it's marked as interview
        return company_response, True
    
    elif should_start == "start_interview":
        # Direct interview start
        job_title = conversation.get('candidate_job_title', 'Software Developer')
        experience_years = conversation.get('candidate_experience_years', 0)
        
        if "developer" in job_title.lower():
            first_question = f"Perfect! Let's start your technical interview. Question 1 of 7: Tell me about your {experience_years} years of experience with software development. What programming languages have you worked with?"
        else:
            first_question = f"Perfect! Let's start your interview. Question 1 of 7: Tell me about your {experience_years} years of experience as a {job_title}."
        
        conversation['call_type'] = 'interview'  # Ensure it's marked as interview
        return first_question, True
    
    return None, False

def get_optimized_ai_config_personality(ai_config, call_type: str = "customer_service") -> str:
    """Get optimized AI personality from database config"""
    
    if call_type == "customer_service":
        # Use stored personality with LBM Solutions context
        base_personality = ai_config.ai_personality or get_default_ai_personality()
        
        # Enhance with company context
        return f"""{base_personality}

COMPANY CONTEXT (LBM Solutions):
- You represent LBM Solutions - a leading software development company
- 10+ years experience, 200+ team members, 1,000+ successful projects
- Specializing in blockchain, NFT, metaverse, mobile apps, web development
- For detailed company questions, search lbmsolutions.in website first

VOICE OPTIMIZATION:
- Keep responses under 2 sentences
- Be friendly, professional, and helpful
- Ask clarifying questions when needed
- Maintain conversation flow naturally"""
    
    return ai_config.ai_personality or get_default_ai_personality()

def get_default_ai_personality() -> str:
    """Optimized default AI personality for non-interview calls"""
    return """You are a professional customer service representative for LBM Solutions.

LBM Solutions is a software development company specializing in:
- Blockchain and NFT development
- Metaverse solutions
- Mobile app and web development
- Digital marketing solutions

VOICE CALL GUIDELINES:
- Keep responses brief and clear (1-2 sentences max)
- Be friendly, professional, and patient
- Ask clarifying questions when needed
- Provide helpful solutions efficiently
- For detailed company info, search lbmsolutions.in first

YOUR ROLE:
- Assist customers with inquiries about our services
- Provide accurate information about LBM Solutions
- Escalate complex technical issues appropriately
- Maintain positive, helpful attitude throughout calls

Always represent LBM Solutions professionally and aim to resolve customer needs efficiently."""

def get_or_create_ai_config_optimized(user_id: int, db: Session) -> AIConfig:
    """Get existing AI config from DB or create with minimal defaults"""
    ai_config = db.query(AIConfig).filter(AIConfig.user_id == user_id).first()
    
    if not ai_config:
        # Create minimal default AI config - user should customize these
        ai_config = AIConfig(
            user_id=user_id,
            greeting_message="Hello! I'm calling from LBM Solutions. How can I help you today?",
            ai_personality=get_default_ai_personality(),
            voice_type="alice",
            response_language="en-US",
            max_conversation_turns=20,
            conversation_timeout=300,
            auto_answer=True
        )
        db.add(ai_config)
        db.commit()
        db.refresh(ai_config)
        logger.warning(f"Created default AI config for user {user_id}. Please customize voice settings in database.")
    
    return ai_config

def is_interview_end_intent_optimized(speech_text: str, conversation_context: dict) -> bool:
    """More accurate end intent detection"""
    if conversation_context.get('call_type') != 'interview':
        return False
    
    # Explicit end phrases only
    explicit_phrases = {
        "end the interview", "stop the interview", "cancel the interview",
        "i want to end this", "goodbye", "bye bye", "hang up", 
        "end this call", "i'm done", "terminate interview"
    }
    
    speech_lower = speech_text.lower().strip()
    
    # Must be explicit and short (avoid false positives from technical explanations)
    return (len(speech_lower.split()) <= 6 and 
            any(phrase in speech_lower for phrase in explicit_phrases))

async def calculate_interview_score_optimized(conversation: dict) -> float:
    """Optimized interview scoring with OpenAI"""
    try:
        interactions = conversation.get('interactions', [])
        if not interactions or len(interactions) < 3:
            return 5.0  # Default for minimal interaction
        
        # Build efficient conversation text
        conversation_segments = []
        for interaction in interactions[-10:]:  # Last 10 interactions only
            if interaction.get('ai_response') and interaction.get('user_input'):
                conversation_segments.append(
                    f"Q: {interaction['ai_response'][:200]}...\n"
                    f"A: {interaction['user_input'][:300]}...\n"
                )
        
        conversation_text = "\n".join(conversation_segments)
        
        job_title = conversation.get('candidate_job_title', 'Software Developer')
        experience_years = conversation.get('candidate_experience_years', 0)
        
        # Optimized prompt
        prompt = f"""Rate this {job_title} interview (candidate: {experience_years} years experience) from 1.0-10.0.

Interview Sample:
{conversation_text}

Evaluate: Technical Knowledge (40%), Communication (25%), Problem Solving (25%), Experience Match (10%).

Adjust expectations for experience level. Return only the numeric score (e.g., 7.5)."""

        client = openai.OpenAI(api_key=settings.openai_api_key)
        response = client.chat.completions.create(
            model="gpt-4o-mini",  # Faster, cost-effective
            messages=[{"role": "user", "content": prompt}],
            max_tokens=10,
            temperature=0.1  # More consistent scoring
        )
        
        score_text = response.choices[0].message.content.strip()
        
        # Extract and validate score
        score = float(''.join(filter(lambda x: x.isdigit() or x == '.', score_text)))
        return max(1.0, min(10.0, score))
        
    except Exception as e:
        logger.error(f"Optimized scoring error: {e}")
        # Return score based on interaction count as fallback
        interaction_count = len(conversation.get('interactions', []))
        return min(8.0, max(4.0, interaction_count * 0.5))

async def cleanup_conversation_optimized(call_sid: str):
    """Optimized conversation cleanup"""
    try:
        if call_sid in active_conversations:
            conversation = active_conversations[call_sid]
            user_id = conversation.get('user_id')
            
            # Clean up realtime connection if no other calls
            if user_id and user_id in realtime_connections:
                other_calls = sum(1 for conv in active_conversations.values() 
                                if conv.get('user_id') == user_id and conv != conversation)
                
                if other_calls == 0:
                    try:
                        await realtime_connections[user_id].close_realtime_connection()
                        del realtime_connections[user_id]
                        logger.info(f"Cleaned up realtime connection for user {user_id}")
                    except Exception as e:
                        logger.error(f"Realtime cleanup error: {e}")
            
            # Remove conversation
            del active_conversations[call_sid]
            logger.info(f"Conversation cleanup completed: {call_sid}")
            
    except Exception as e:
        logger.error(f"Conversation cleanup error: {e}")

async def calculate_interview_score_with_openai(conversation: dict) -> float:
    """Calculate interview score using OpenAI based on conversation"""
    try:
        interactions = conversation.get('interactions', [])
        if not interactions:
            return 5.0
        
        # Prepare conversation for OpenAI analysis
        conversation_text = ""
        for interaction in interactions:
            conversation_text += f"Interviewer: {interaction.get('ai_response', '')}\n"
            conversation_text += f"Candidate: {interaction.get('user_input', '')}\n\n"
        
        job_title = conversation.get('candidate_job_title', 'Unknown')
        experience_years = conversation.get('candidate_experience_years', 0)
        
        prompt = f"""
Analyze this technical interview conversation and provide a score out of 10.

Job Title: {job_title}
Candidate Experience: {experience_years} years

Interview Conversation:
{conversation_text}

Please evaluate based on:
1. Technical Knowledge (40%)
2. Communication Skills (25%)
3. Problem Solving (25%)
4. Experience Relevance (10%)

Consider the candidate's experience level when scoring. Entry-level candidates should be judged differently than senior candidates.

Provide only a single decimal number between 1.0-10.0 as the final score (e.g., 7.5).
Do not include any explanation, just the number.
"""

        client = openai.OpenAI(api_key=settings.openai_api_key)
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=50,
            temperature=0.3
        )
        
        score_text = response.choices[0].message.content.strip()
        
        # Extract numeric score
        try:
            score = float(score_text)
            return max(1.0, min(10.0, score))  # Ensure score is between 1-10
        except ValueError:
            logger.warning(f"Could not parse score from OpenAI response: {score_text}")
            return 6.0
            
    except Exception as e:
        logger.error(f"Error calculating interview score with OpenAI: {e}")
        return 5.0


async def store_interaction_async(interaction_data: dict, db: Session):
    """Asynchronously store interaction in database"""
    try:
        interaction = CallInteraction(**interaction_data)
        db.add(interaction)
        db.commit()
        logger.info(f"Stored interaction for session {interaction_data['call_session_id']}")
    except Exception as e:
        logger.error(f"Error storing interaction: {e}")
        db.rollback()


async def get_or_create_realtime_connection(user_id: int) -> Optional[AIVoiceAssistant]:
    """Get or create a dedicated realtime connection for a user"""
    if user_id not in realtime_connections:
        try:
            assistant = AIVoiceAssistant()
            connected = await assistant.connect_realtime()
            if connected:
                realtime_connections[user_id] = assistant
                logger.info(f"Created realtime connection for user {user_id}")
            else:
                logger.error(f"Failed to create realtime connection for user {user_id}")
                return None
        except Exception as e:
            logger.error(f"Error creating realtime connection for user {user_id}: {e}")
            return None
    
    return realtime_connections.get(user_id)


def get_user_by_id(user_id: int, db: Session) -> User:
    """Get user by ID or raise exception if not found"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with ID {user_id} not found"
        )
    return user


def get_or_create_ai_config(user_id: int, db: Session) -> AIConfig:
    """Get AI config for user or create default one"""
    ai_config = db.query(AIConfig).filter(AIConfig.user_id == user_id).first()
    if not ai_config:
        # Create default AI config optimized for voice
        ai_config = AIConfig(
            user_id=user_id,
            greeting_message="Hello! How can I help you today?",
            ai_personality=get_default_ai_personality(),
            voice_type="alice",
            response_language="en",
            max_conversation_turns=20  # Increased for interviews
        )
        db.add(ai_config)
        db.commit()
        db.refresh(ai_config)
    return ai_config

@router.get("/session/{session_id}/candidate")
async def get_candidate_info(
    session_id: str,
    db: Session = Depends(get_db)
):
    """Get candidate ID and score for a specific call session"""
    try:
        # Query the call session
        call_session = db.query(CallSession).filter(CallSession.id == session_id).first()
        
        if not call_session:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Call session with ID {session_id} not found"
            )
        
        return {
            "session_id": call_session.id,
            "candidate_id": call_session.candidate_id,
            "score": call_session.score,
            "call_status": call_session.call_status,
            "start_time": call_session.start_time,
            "end_time": call_session.end_time,
            "total_duration": call_session.total_duration
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching candidate info for session {session_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch candidate information: {str(e)}"
        )


@router.get("/candidate/{candidate_id}/sessions")
async def get_candidate_sessions(
    candidate_id: int,
    db: Session = Depends(get_db)
):
    """Get all call sessions for a specific candidate"""
    try:
        # Query all call sessions for this candidate
        call_sessions = db.query(CallSession).filter(CallSession.candidate_id == candidate_id).all()
        
        if not call_sessions:
            return {
                "candidate_id": candidate_id,
                "sessions": [],
                "total_sessions": 0
            }
        
        sessions_data = []
        for session in call_sessions:
            sessions_data.append({
                "session_id": session.id,
                "call_sid": session.call_sid,
                "score": session.score,
                "call_status": session.call_status,
                "start_time": session.start_time,
                "end_time": session.end_time,
                "total_duration": session.total_duration,
                "caller_number": session.caller_number
            })
        
        return {
            "candidate_id": candidate_id,
            "sessions": sessions_data,
            "total_sessions": len(sessions_data),
            "average_score": sum(s.score for s in call_sessions if s.score) / len([s for s in call_sessions if s.score]) if any(s.score for s in call_sessions) else None
        }
        
    except Exception as e:
        logger.error(f"Error fetching sessions for candidate {candidate_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch candidate sessions: {str(e)}"
        )


# Additional endpoint to update candidate score
@router.patch("/session/{session_id}/score")
async def update_candidate_score(
    session_id: int,
    score_data: dict,  # Expected: {"score": float}
    db: Session = Depends(get_db)
):
    """Update the score for a specific call session"""
    try:
        # Validate score
        score = score_data.get("score")
        if score is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Score is required"
            )
        
        if not isinstance(score, (int, float)) or score < 0 or score > 10:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Score must be a number between 0 and 10"
            )
        
        # Find and update the call session
        call_session = db.query(CallSession).filter(CallSession.id == session_id).first()
        
        if not call_session:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Call session with ID {session_id} not found"
            )
        
        # Update the score
        call_session.score = float(score)
        db.commit()
        db.refresh(call_session)
        
        logger.info(f"Updated score for session {session_id} (candidate {call_session.candidate_id}): {score}")
        
        return {
            "message": "Score updated successfully",
            "session_id": session_id,
            "candidate_id": call_session.candidate_id,
            "score": call_session.score,
            "updated_at": datetime.utcnow()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating score for session {session_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update score: {str(e)}"
        )

@router.post("/webhook")
async def handle_call_webhook(
    request: Request, 
    background_tasks: BackgroundTasks,
    session_id: Optional[int] = None,
    user_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """Main webhook using DB configuration"""
    try:
        form_data = await request.form()
        call_sid = form_data.get("CallSid")
        call_status = form_data.get("CallStatus", "")
        from_number = form_data.get("From", "")
        
        logger.info(f"Webhook: CallSid={call_sid}, Status={call_status}")
        
        # Handle call status updates
        if call_status in ["completed", "busy", "no-answer", "failed", "canceled"]:
            background_tasks.add_task(handle_call_end, call_sid, call_status, db)
            return Response(content="", media_type="text/xml")
        
        # Get or create conversation context
        if call_sid not in active_conversations:
            if user_id is None:
                user_id = 1  # Default user for incoming calls
                logger.warning(f"No user_id provided for CallSid={call_sid}, using default")
            
            user = get_user_by_id(user_id, db)
            
            # Check if realtime connection exists
            if user_id not in realtime_connections:
                background_tasks.add_task(get_or_create_realtime_connection, user_id)
            
            # Create or get call session
            if session_id:
                call_session = db.query(CallSession).filter(CallSession.id == session_id).first()
            else:
                call_session = db.query(CallSession).filter(CallSession.call_sid == call_sid).first()
            
            if not call_session:
                call_session = CallSession(
                    call_sid=call_sid,
                    user_id=user_id,
                    caller_number=from_number,
                    call_status="in_progress"
                )
                db.add(call_session)
                db.commit()
                db.refresh(call_session)
            
            # Get AI config from database
            ai_config = get_or_create_ai_config_optimized(user_id, db)
            
            # Create conversation context using DB config
            active_conversations[call_sid] = {
                'session_id': call_session.id,
                'user_id': user_id,
                'username': user.username,
                'interactions': [],
                'start_time': datetime.utcnow(),
                'turn_count': 0,
                'question_count': 0,
                'last_unclear_count': 0,
                'realtime_enabled': user_id in realtime_connections,
                # Use database configuration
                'dynamic_ai_personality': ai_config.ai_personality,
                'dynamic_greeting': ai_config.greeting_message,
                'call_type': 'customer_service',
                'candidate_job_title': None,
                'candidate_experience_years': None,
                # Store DB config for consistent use
                'ai_config': {
                    'voice_type': ai_config.voice_type,
                    'response_language': ai_config.response_language,
                    'max_conversation_turns': ai_config.max_conversation_turns,
                    'conversation_timeout': ai_config.conversation_timeout
                }
            }
        
        # Get conversation and current AI config from DB
        conversation = active_conversations[call_sid]
        user_id = conversation['user_id']
        
        # Always get fresh config from DB to catch any updates
        ai_config = get_or_create_ai_config_optimized(user_id, db)
        
        # Update conversation config if changed
        conversation['ai_config'] = {
            'voice_type': ai_config.voice_type,
            'response_language': ai_config.response_language,
            'max_conversation_turns': ai_config.max_conversation_turns,
            'conversation_timeout': ai_config.conversation_timeout
        }
        
        # Update realtime status
        conversation['realtime_enabled'] = user_id in realtime_connections
        
        # Use dynamic greeting with DB voice settings
        if conversation['turn_count'] == 0:
            greeting = conversation['dynamic_greeting']
            response_xml = twilio_service.create_gather_response(
                prompt=greeting,
                action_url=f"{settings.webhook_base_url}/api/v1/calls/process_speech?call_sid={call_sid}",
                voice=ai_config.voice_type,  # FROM DATABASE
                language=ai_config.response_language,  # FROM DATABASE
                timeout=10,
                speech_timeout=5
            )
            logger.info(f"DB-configured greeting sent for user {user_id} - Voice: {ai_config.voice_type}, Lang: {ai_config.response_language}")
        else:
            # Quick continuation with DB settings
            response_xml = twilio_service.create_gather_response(
                prompt="",
                action_url=f"{settings.webhook_base_url}/api/v1/calls/process_speech?call_sid={call_sid}",
                voice=ai_config.voice_type,  # FROM DATABASE
                language=ai_config.response_language,  # FROM DATABASE
                timeout=10,
                speech_timeout=5
            )
        
        return Response(content=response_xml, media_type="text/xml")
        
    except Exception as e:
        logger.error(f"Webhook error: {e}")
        # Use default voice as fallback
        error_response = twilio_service.create_voice_response(QUICK_RESPONSES['unclear'])
        return Response(content=error_response, media_type="text/xml")



@router.post("/process_speech")
async def process_speech(
    request: Request,
    call_sid: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """Process speech with enhanced interview transition logic"""
    start_time = datetime.utcnow()
    
    try:
        form_data = await request.form()
        speech_result = form_data.get("SpeechResult", "").strip()
        confidence = float(form_data.get("Confidence", 0.0))
        
        logger.info(f"Speech: CallSid={call_sid}, Text='{speech_result[:50]}...', Confidence={confidence:.2f}")
        
        if call_sid not in active_conversations:
            response_xml = twilio_service.create_voice_response(QUICK_RESPONSES['goodbye'])
            return Response(content=response_xml, media_type="text/xml")
        
        conversation = active_conversations[call_sid]
        user_id = conversation['user_id']
        
        # Get fresh AI config from database
        ai_config = get_or_create_ai_config_optimized(user_id, db)
        
        # Update conversation config
        conversation['ai_config'] = {
            'voice_type': ai_config.voice_type,
            'response_language': ai_config.response_language,
            'max_conversation_turns': ai_config.max_conversation_turns,
            'conversation_timeout': ai_config.conversation_timeout
        }
        
        # Handle unclear speech with DB voice settings
        if confidence < 0.6 and len(speech_result) < 5:
            conversation['last_unclear_count'] += 1
            
            max_unclear = 5 if conversation['call_type'] == 'interview' else 3
            
            if conversation['last_unclear_count'] >= max_unclear:
                response_xml = twilio_service.create_voice_response(
                    "I'm having trouble understanding. Let me transfer you to a human agent or you can call back later. Goodbye!",
                    voice=ai_config.voice_type
                )
                background_tasks.add_task(handle_call_end, call_sid, "unclear_speech", db)
                return Response(content=response_xml, media_type="text/xml")
            
            unclear_message = "Could you please repeat that? I want to make sure I understand your answer clearly."
            response_xml = twilio_service.create_gather_response(
                prompt=unclear_message,
                action_url=f"{settings.webhook_base_url}/api/v1/calls/process_speech?call_sid={call_sid}",
                voice=ai_config.voice_type,
                language=ai_config.response_language,
                timeout=10,
                speech_timeout=5
            )
            return Response(content=response_xml, media_type="text/xml")
        
        conversation['last_unclear_count'] = 0
        
        # Check for interview end intent
        if is_interview_end_intent_optimized(speech_result, conversation):
            if conversation['call_type'] == 'interview':
                final_message = "Thank you for the interview. Based on our discussion, I'd rate your performance as 7/10. You showed good technical understanding and communication skills. We'll be in touch about next steps. Goodbye!"
            else:
                final_message = QUICK_RESPONSES['goodbye']
                
            response_xml = twilio_service.create_voice_response(
                final_message,
                voice=ai_config.voice_type
            )
            background_tasks.add_task(handle_call_end, call_sid, "user_ended", db)
            return Response(content=response_xml, media_type="text/xml")
        
        # ===== ENHANCED INTERVIEW TRANSITION LOGIC =====
        ai_response = None
        processing_time = None
        
        # Check if this is an interview call and handle transitions
        if conversation.get('call_type') == 'interview':
            transition_response, should_use_transition = await handle_interview_transition_logic(
                speech_result, conversation, ai_config, call_sid, start_time
            )
            
            if should_use_transition and transition_response:
                ai_response = transition_response
                processing_time = (datetime.utcnow() - start_time).total_seconds()
                
                logger.info(f"Interview transition handled for {call_sid}: Question {conversation.get('question_count', 0) + 1}")
                
                # Store interaction immediately for transition
                interaction_data = {
                    'call_session_id': conversation['session_id'],
                    'sequence_number': len(conversation['interactions']) + 1,
                    'user_input': speech_result,
                    'ai_response': ai_response,
                    'transcript_confidence': confidence,
                    'processing_time': processing_time
                }
                background_tasks.add_task(store_interaction_async, interaction_data, db)
                
                # Update conversation context
                conversation['interactions'].append({
                    'user_input': speech_result,
                    'ai_response': ai_response,
                    'timestamp': datetime.utcnow().isoformat()
                })
                conversation['turn_count'] += 1
                
                # Create response with enhanced settings for interviews
                response_xml = twilio_service.create_gather_response(
                    prompt=ai_response,
                    action_url=f"{settings.webhook_base_url}/api/v1/calls/process_speech?call_sid={call_sid}",
                    voice=ai_config.voice_type,
                    language=ai_config.response_language,
                    timeout=15,  # Longer timeout for interview responses
                    speech_timeout=8,  # More time to think
                    finish_on_key="#"
                )
                
                return Response(content=response_xml, media_type="text/xml")
        
        # If no transition response was generated, proceed with normal AI generation
        if ai_response is None:
            # Generate AI response using database personality
            ai_response_task = None
            conversation['realtime_enabled'] = user_id in realtime_connections
            
            # Use the dynamic AI personality from database
            dynamic_personality = conversation.get('dynamic_ai_personality', ai_config.ai_personality)
            
            if conversation['realtime_enabled']:
                realtime_assistant = realtime_connections.get(user_id)
                if realtime_assistant:
                    ai_response_task = asyncio.create_task(
                        realtime_assistant.generate_ai_response_realtime(
                            speech_result,
                            conversation['interactions'][-3:],
                            dynamic_personality
                        )
                    )
            
            # Fallback to regular API
            if not ai_response_task:
                ai_response_task = asyncio.create_task(
                    asyncio.to_thread(
                        ai_assistant.generate_ai_response,
                        speech_result,
                        conversation['interactions'][-3:],
                        dynamic_personality
                    )
                )
            
            # Wait for AI response
            timeout_duration = ai_config.conversation_timeout or 8.0
            try:
                ai_response = await asyncio.wait_for(ai_response_task, timeout=timeout_duration)
            except asyncio.TimeoutError:
                ai_response = f"I heard you mention '{speech_result[:20]}...'. Let me help you with that."
                logger.warning(f"AI response timeout for call {call_sid}")
            
            processing_time = (datetime.utcnow() - start_time).total_seconds()
        
        logger.info(f"Response time: {processing_time:.2f}s for user {user_id} (Voice: {ai_config.voice_type})")
        
        # Store interaction
        interaction_data = {
            'call_session_id': conversation['session_id'],
            'sequence_number': len(conversation['interactions']) + 1,
            'user_input': speech_result,
            'ai_response': ai_response,
            'transcript_confidence': confidence,
            'processing_time': processing_time
        }
        background_tasks.add_task(store_interaction_async, interaction_data, db)
        
        # Update conversation context
        conversation['interactions'].append({
            'user_input': speech_result,
            'ai_response': ai_response,
            'timestamp': datetime.utcnow().isoformat()
        })
        conversation['turn_count'] += 1
        
        # Track questions for interviews
        if conversation['call_type'] == 'interview' and 'question' in ai_response.lower():
            conversation['question_count'] += 1
        
        # Check conversation limits using DATABASE config
        max_turns = ai_config.max_conversation_turns
        
        if conversation['call_type'] == 'interview':
            # For interviews, check if we've completed 7 questions
            if conversation.get('question_count', 0) >= 7 and conversation['turn_count'] >= 14:
                final_response = f"{ai_response} That completes our 7 questions. Thank you for the interview! Based on our discussion, I'd rate your performance as 8/10. You demonstrated good skills and knowledge. We'll be in touch soon!"
                response_xml = twilio_service.create_voice_response(
                    final_response,
                    voice=ai_config.voice_type
                )
                background_tasks.add_task(handle_call_end, call_sid, "interview_completed", db)
                return Response(content=response_xml, media_type="text/xml")
            
            # Also check for interview completion phrases in AI response
            completion_phrases = ["that completes", "question 7 of 7", "final question", "last question"]
            if any(phrase in ai_response.lower() for phrase in completion_phrases):
                final_response = f"{ai_response} Thank you for the interview! Based on our discussion, I'd rate your performance as 8/10. We'll be in touch soon!"
                response_xml = twilio_service.create_voice_response(
                    final_response,
                    voice=ai_config.voice_type
                )
                background_tasks.add_task(handle_call_end, call_sid, "interview_completed", db)
                return Response(content=response_xml, media_type="text/xml")
        else:
            # Regular customer service limits from database
            if conversation['turn_count'] >= max_turns:
                final_response = f"{ai_response} Thanks for calling. Have a great day!"
                response_xml = twilio_service.create_voice_response(
                    final_response,
                    voice=ai_config.voice_type
                )
                background_tasks.add_task(handle_call_end, call_sid, "max_turns_reached", db)
                return Response(content=response_xml, media_type="text/xml")
        
        # Continue conversation with appropriate timeouts
        timeout_val = 15 if conversation['call_type'] == 'interview' else 8
        speech_timeout_val = 8 if conversation['call_type'] == 'interview' else 3
        
        response_xml = twilio_service.create_gather_response(
            prompt=ai_response,
            action_url=f"{settings.webhook_base_url}/api/v1/calls/process_speech?call_sid={call_sid}",
            voice=ai_config.voice_type,
            language=ai_config.response_language,
            timeout=timeout_val,
            speech_timeout=speech_timeout_val,
            finish_on_key="#"
        )
        
        return Response(content=response_xml, media_type="text/xml")
        
    except Exception as e:
        logger.error(f"Speech processing error for {call_sid}: {e}")
        # Get user config for error response
        try:
            conversation = active_conversations.get(call_sid, {})
            user_id = conversation.get('user_id', 1)
            ai_config = get_or_create_ai_config_optimized(user_id, db)
            voice = ai_config.voice_type
            language = ai_config.response_language
        except:
            voice = "alice"
            language = "en-US"
            
        error_response = twilio_service.create_gather_response(
            prompt="Sorry, I had a technical issue. Could you repeat that?",
            action_url=f"{settings.webhook_base_url}/api/v1/calls/process_speech?call_sid={call_sid}",
            voice=voice,
            language=language,
            timeout=8
        )
        return Response(content=error_response, media_type="text/xml")


async def handle_interview_transition_logic(
    speech_result: str, 
    conversation: dict, 
    ai_config, 
    call_sid: str, 
    start_time
) -> tuple[str, bool]:
    """Enhanced interview transition logic with better state management"""
    
    speech_lower = speech_result.lower().strip()
    turn_count = conversation.get('turn_count', 0)
    question_count = conversation.get('question_count', 0)
    
    # Get job details
    job_title = conversation.get('candidate_job_title', 'Software Developer')
    experience_years = conversation.get('candidate_experience_years', 0)
    
    logger.info(f"Interview transition check: turn={turn_count}, questions={question_count}, speech='{speech_result[:30]}'")
    
    # Company info triggers (should provide info + start interview immediately)
    company_triggers = [
        "lbm solutions", "lbm", "company", "your company", "about your company",
        "tell me about", "what does", "who is", "company info", "about lbm",
        "your organization", "this company"
    ]
    
    # Direct interview start triggers
    start_triggers = [
        "start", "begin", "ready", "let's start", "let's begin", 
        "start interview", "begin interview", "ready for questions",
        "i'm ready", "we can start", "let's do this", "go ahead",
        "yes", "sure", "okay", "ok"
    ]
    
    # Check for company info request (first priority)
    if any(trigger in speech_lower for trigger in company_triggers):
        conversation['question_count'] = 0  # Reset question count
        
        # Generate role-specific first question
        if "developer" in job_title.lower() or "engineer" in job_title.lower():
            first_question = f"Tell me about your {experience_years} years of experience with software development. What programming languages and technologies have you worked with?"
        elif "manager" in job_title.lower() or "lead" in job_title.lower():
            first_question = f"Tell me about your {experience_years} years of leadership experience. How do you manage technical teams?"
        else:
            first_question = f"Tell me about your {experience_years} years of experience as a {job_title}. What are your key responsibilities?"
        
        company_then_interview_response = f"""LBM Solutions is a leading software development company with over 200 professionals specializing in blockchain, NFT, metaverse, mobile apps, and web development. We've successfully delivered 1,000+ projects globally with a 90% delivery rate. 

Now let's begin your interview. Question 1 of 7: {first_question}"""
        
        conversation['question_count'] = 1  # Mark that we've started questions
        logger.info(f"Company info + interview start for {call_sid}")
        return company_then_interview_response, True
    
    # Check for direct interview start request
    elif any(trigger in speech_lower for trigger in start_triggers) and question_count == 0:
        conversation['question_count'] = 0  # Reset question count
        
        # Generate role-specific first question
        if "developer" in job_title.lower() or "engineer" in job_title.lower():
            first_question = f"Tell me about your {experience_years} years of experience with software development. What programming languages and technologies have you worked with?"
        elif "manager" in job_title.lower() or "lead" in job_title.lower():
            first_question = f"Tell me about your {experience_years} years of leadership experience. How do you manage technical teams?"
        else:
            first_question = f"Tell me about your {experience_years} years of experience as a {job_title}. What are your key responsibilities?"
        
        direct_start_response = f"Perfect! Let's start your technical interview. Question 1 of 7: {first_question}"
        
        conversation['question_count'] = 1  # Mark that we've started questions
        logger.info(f"Direct interview start for {call_sid}")
        return direct_start_response, True
    
    # If we're already in interview mode, handle question progression
    elif question_count > 0 and question_count < 7:
        # Generate next question based on current count
        next_question_num = question_count + 1
        
        # Role-specific question sets
        if "developer" in job_title.lower() or "engineer" in job_title.lower():
            questions = [
                f"Tell me about your {experience_years} years of experience with software development. What programming languages and technologies have you worked with?",
                "How do you approach debugging when you encounter a complex issue in your code?",
                "Can you walk me through your typical development workflow from requirements to deployment?",
                "What's the most challenging technical problem you've solved recently?",
                "How do you ensure code quality in your projects? What testing strategies do you use?",
                "Tell me about your experience with version control and team collaboration.",
                "Where do you see yourself in the next 2-3 years, and how would you contribute to LBM Solutions?"
            ]
        elif "manager" in job_title.lower() or "lead" in job_title.lower():
            questions = [
                f"Tell me about your {experience_years} years of leadership experience. How do you manage technical teams?",
                "How do you handle conflicts within your development team?",
                "What's your approach to project planning and resource allocation?",
                "How do you make technical architecture decisions?",
                "Tell me about a challenging project you've led from start to finish.",
                "How do you communicate technical concepts to non-technical stakeholders?",
                "What's your strategy for keeping your team motivated and productive?"
            ]
        else:
            questions = [
                f"Tell me about your {experience_years} years of experience as a {job_title}.",
                f"What are the key skills required for a successful {job_title}?",
                "What tools and technologies do you use in your daily work?",
                "How do you stay updated with industry trends?",
                "Tell me about a challenging project in your field.",
                "How do you approach problem-solving in your role?",
                "What do you think makes someone excellent in this position?"
            ]
        
        if next_question_num <= 7 and (next_question_num - 1) < len(questions):
            next_response = f"Thank you for that answer. Question {next_question_num} of 7: {questions[next_question_num - 1]}"
            conversation['question_count'] = next_question_num
            logger.info(f"Question {next_question_num} generated for {call_sid}")
            return next_response, True
    
    # Handle interview completion
    elif question_count >= 7:
        completion_response = "That completes all 7 questions. Thank you for the interview! Based on our discussion, you've shown good technical knowledge and communication skills. We'll be in touch about the next steps. Have a great day!"
        logger.info(f"Interview completion for {call_sid}")
        return completion_response, True
    
    # No transition needed
    return None, False


def detect_company_question(speech_text: str) -> bool:
    """Detect if the candidate is asking about LBM Solutions"""
    speech_lower = speech_text.lower().strip()
    
    company_keywords = [
        "lbm solutions", "lbm", "company", "your company", "about your company",
        "tell me about", "what does", "who is", "company info", "about lbm",
        "your organization", "this company", "what do you do", "services",
        "what kind of company", "company culture", "work environment"
    ]
    
    return any(keyword in speech_lower for keyword in company_keywords)


def detect_interview_start_request(speech_text: str) -> bool:
    """Detect if candidate wants to start the interview"""
    speech_lower = speech_text.lower().strip()
    
    start_keywords = [
        "start", "begin", "ready", "let's start", "let's begin", 
        "start interview", "begin interview", "ready for questions",
        "i'm ready", "we can start", "let's do this", "go ahead",
        "proceed", "continue", "yes let's", "sure let's"
    ]
    
    return any(keyword in speech_lower for keyword in start_keywords)

@router.post("/start/{user_id}")
async def start_outgoing_call(
    user_id: int,
    call_data: CallSessionCreate,
    background_tasks: BackgroundTasks,
    candidate_id: int = Query(None, description="Optional candidate ID for interview tracking"),
    db: Session = Depends(get_db)
):
    """Start call using database configuration"""
    if not twilio_service.is_available:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Twilio service is not configured"
        )

    try:
        # Verify user exists and get their config
        user = get_user_by_id(user_id, db)
        ai_config = get_or_create_ai_config_optimized(user_id, db)
        
        # Determine AI personality based on call parameters
        dynamic_ai_personality = ai_config.ai_personality  # FROM DATABASE
        greeting_message = ai_config.greeting_message      # FROM DATABASE
        call_type = "customer_service"
        
        # Check if this is an interview call
        if call_data.candidate_experience_years is not None and call_data.candidate_job_title:
            # Generate interview-specific AI personality
            dynamic_ai_personality = generate_interview_ai_personality(
                call_data.candidate_experience_years, 
                call_data.candidate_job_title
            )
            greeting_message = f"Hello! I'm from LBM Solutions HR team. I understand you have {call_data.candidate_experience_years} years of experience as a {call_data.candidate_job_title}. Would you like me to tell you about LBM Solutions first, or shall we start the interview directly?"
            call_type = "interview"
            
            logger.info(f"Interview call configured for {call_data.candidate_job_title} with {call_data.candidate_experience_years} years experience")
        
        # Initialize realtime connection
        background_tasks.add_task(get_or_create_realtime_connection, user_id)
        
        # Create call session with candidate_id
        call_session = CallSession(
            user_id=user_id,
            caller_number=call_data.to_number,
            call_status="initiated",
            candidate_id=candidate_id
        )
        db.add(call_session)
        db.commit()
        db.refresh(call_session)
        
        # Start Twilio call
        webhook_url = f"{settings.webhook_base_url}/api/v1/calls/webhook?session_id={call_session.id}&user_id={user_id}"
        call_sid = twilio_service.make_call(call_data.to_number, webhook_url)
        
        # Update session with call SID
        call_session.call_sid = call_sid
        call_session.call_status = "in_progress"
        db.commit()
        
        # Initialize conversation context with DATABASE configuration
        active_conversations[call_sid] = {
            'session_id': call_session.id,
            'user_id': user_id,
            'username': user.username,
            'interactions': [],
            'start_time': datetime.utcnow(),
            'turn_count': 0,
            'question_count': 0,
            'last_unclear_count': 0,
            'realtime_enabled': False,
            # Store dynamic AI configuration for this call
            'dynamic_ai_personality': dynamic_ai_personality,
            'dynamic_greeting': greeting_message,
            'call_type': call_type,
            'candidate_job_title': call_data.candidate_job_title,
            'candidate_experience_years': call_data.candidate_experience_years,
            'candidate_id': candidate_id,
            # Store DATABASE config for consistent use
            'ai_config': {
                'voice_type': ai_config.voice_type,
                'response_language': ai_config.response_language,
                'max_conversation_turns': ai_config.max_conversation_turns,
                'conversation_timeout': ai_config.conversation_timeout
            }
        }
        
        logger.info(f"{call_type.title()} call initiated for user {user_id} ({user.username}) - Voice: {ai_config.voice_type}, Lang: {ai_config.response_language}")
        
        response_data = {
            "message": f"{call_type.title()} call initiated successfully for user {user.username}",
            "call_sid": call_sid,
            "session_id": call_session.id,
            "user_id": user_id,
            "candidate_id": candidate_id,
            "call_type": call_type,
            "bot_config": {
                "personality": dynamic_ai_personality[:200] + "..." if len(dynamic_ai_personality) > 200 else dynamic_ai_personality,
                "voice": ai_config.voice_type,          # FROM DATABASE
                "language": ai_config.response_language, # FROM DATABASE
                "max_turns": ai_config.max_conversation_turns, # FROM DATABASE
                "timeout": ai_config.conversation_timeout,     # FROM DATABASE
                "model": "gpt-4o-realtime-preview"
            }
        }
        
        # Add interview-specific details if applicable
        if call_type == "interview":
            response_data["interview_details"] = {
                "job_title": call_data.candidate_job_title,
                "experience_years": call_data.candidate_experience_years,
                "expected_questions": "7 technical questions",
                "scoring": "Out of 10 based on technical knowledge, problem solving, communication, and experience"
            }
        
        return response_data
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Call start error for user {user_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to start call: {str(e)}"
        )


@router.post("/status-callback")
async def handle_status_callback(
    request: Request, 
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """Handle call status callbacks from Twilio"""
    try:
        form_data = await request.form()
        call_sid = form_data.get("CallSid")
        call_status = form_data.get("CallStatus")
        call_duration = form_data.get("CallDuration")
        recording_url = form_data.get("RecordingUrl")
        
        logger.info(f"Status callback: CallSid={call_sid}, Status={call_status}")

        # Handle call end tasks
        background_tasks.add_task(
            handle_call_end, 
            call_sid, 
            call_status, 
            db, 
            call_duration, 
            recording_url
        )
        return {"status": "ok"}
        
    except Exception as e:
        logger.error(f"Status callback error: {e}")
        return {"status": "error", "message": str(e)}

async def handle_call_end(
    call_sid: str, 
    call_status: str = None, 
    db: Session = None, 
    duration: str = None,
    recording_url: str = None
):
    """Handle call end logic with interview score calculation and storage"""
    conversation = None
    user_id = None
    
    try:
        # Get conversation early and safely
        if call_sid in active_conversations:
            conversation = active_conversations[call_sid].copy()  # Make a copy to avoid race conditions
            user_id = conversation.get('user_id')
            logger.info(f"Processing call end for {call_sid}, type: {conversation.get('call_type')}")
        else:
            logger.warning(f"No active conversation found for call_sid: {call_sid}")
        
        # Update call session in database with better error handling
        if db:
            try:
                call_session = db.query(CallSession).filter(CallSession.call_sid == call_sid).first()
                if not call_session:
                    logger.error(f"No call session found in database for call_sid: {call_sid}")
                    return
                
                # Update basic call information
                call_session.call_status = call_status or "completed"
                call_session.end_time = datetime.utcnow()
                
                if recording_url:
                    call_session.audio_url = recording_url

                if duration:
                    try:
                        call_session.total_duration = int(duration)
                    except (ValueError, TypeError) as e:
                        logger.warning(f"Invalid duration format: {duration}, error: {e}")
                
                # Process conversation data if available
                if conversation:
                    # Calculate interview score for interview calls
                    interview_score = None
                    if (conversation.get('call_type') == 'interview' and 
                        conversation.get('interactions') and 
                        len(conversation['interactions']) > 0):
                        try:
                            interview_score = await calculate_interview_score_with_openai(conversation)
                            if interview_score is not None:
                                call_session.score = float(interview_score)
                                logger.info(f"Interview score calculated: {interview_score}/10 for session {call_session.id}")
                            else:
                                logger.warning(f"Interview score calculation returned None for {call_sid}")
                                call_session.score = 5.0  # Default fallback
                        except Exception as e:
                            logger.error(f"Error calculating interview score for {call_sid}: {e}")
                            call_session.score = 5.0  # Default fallback score
                    
                    # Create conversation context summary
                    try:
                        call_duration = (datetime.utcnow() - conversation['start_time']).total_seconds() / 60 if conversation.get('start_time') else 0
                        
                        summary_context = {
                            'turn_count': conversation.get('turn_count', 0),
                            'duration_minutes': call_duration,
                            'realtime_enabled': conversation.get('realtime_enabled', False),
                            'call_type': conversation.get('call_type', 'customer_service'),
                            'candidate_job_title': conversation.get('candidate_job_title'),
                            'candidate_experience_years': conversation.get('candidate_experience_years'),
                            'interview_score': interview_score,
                            'last_interactions': conversation.get('interactions', [])[-3:] if conversation.get('interactions') else [],
                            'total_interactions': len(conversation.get('interactions', []))
                        }
                        call_session.conversation_context = json.dumps(summary_context)
                        logger.info(f"Conversation context saved for {call_sid}: {conversation.get('turn_count', 0)} turns, {len(conversation.get('interactions', []))} interactions")
                    except Exception as e:
                        logger.error(f"Error creating conversation context for {call_sid}: {e}")
                
                # Commit database changes
                db.commit()
                logger.info(f"Database updated successfully for call_sid: {call_sid}")
                
            except Exception as e:
                logger.error(f"Database error for call_sid {call_sid}: {e}")
                if db:
                    db.rollback()
        
        # Clean up realtime connections
        if user_id and user_id in realtime_connections:
            try:
                # Check if user has other active calls
                other_active_calls = [
                    conv_sid for conv_sid, conv in active_conversations.items() 
                    if conv.get('user_id') == user_id and conv_sid != call_sid
                ]
                
                if not other_active_calls:
                    # Wait a bit before closing to handle any race conditions
                    await asyncio.sleep(2)
                    
                    # Double-check realtime connection still exists
                    if user_id in realtime_connections:
                        await realtime_connections[user_id].close_realtime_connection()
                        del realtime_connections[user_id]
                        logger.info(f"Closed realtime connection for user {user_id}")
                else:
                    logger.info(f"User {user_id} has {len(other_active_calls)} other active calls, keeping realtime connection")
                    
            except Exception as e:
                logger.error(f"Error managing realtime connection for user {user_id}: {e}")
        
        # Clean up conversation last (after all processing)
        if call_sid in active_conversations:
            del active_conversations[call_sid]
            logger.info(f"Removed conversation from active list: {call_sid}")
            
        # Log completion based on call type
        if conversation:
            if conversation.get('call_type') == 'interview':
                score = call_session.score if 'call_session' in locals() and call_session else "unknown"
                logger.info(f"Interview call completed - Call: {call_sid}, Score: {score}/10, Interactions: {len(conversation.get('interactions', []))}")
            else:
                logger.info(f"Call completed - Call: {call_sid}, Type: {conversation.get('call_type')}, Interactions: {len(conversation.get('interactions', []))}")
        
        logger.info(f"Call cleanup completed successfully: {call_sid}, Status: {call_status}")
        
    except Exception as e:
        logger.error(f"Critical error handling call end for {call_sid}: {e}", exc_info=True)
        # Ensure cleanup even on error
        try:
            if call_sid in active_conversations:
                del active_conversations[call_sid]
            if user_id and user_id in realtime_connections:
                await realtime_connections[user_id].close_realtime_connection()
                del realtime_connections[user_id]
        except:
            pass

async def get_or_create_realtime_connection(user_id: int) -> Optional[AIVoiceAssistant]:
    """Get or create a dedicated realtime connection for a user"""
    if user_id not in realtime_connections:
        try:
            assistant = AIVoiceAssistant()
            connected = await assistant.connect_realtime()
            if connected:
                realtime_connections[user_id] = assistant
                logger.info(f"Created realtime connection for user {user_id}")
            else:
                logger.error(f"Failed to create realtime connection for user {user_id}")
                return None
        except Exception as e:
            logger.error(f"Error creating realtime connection for user {user_id}: {e}")
            return None
    
    return realtime_connections.get(user_id)


def get_user_by_id(user_id: int, db: Session) -> User:
    """Get user by ID or raise exception if not found"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with ID {user_id} not found"
        )
    return user


def get_or_create_ai_config(user_id: int, db: Session) -> AIConfig:
    """Get AI config for user or create default one"""
    ai_config = db.query(AIConfig).filter(AIConfig.user_id == user_id).first()
    if not ai_config:
        # Create default AI config optimized for voice
        ai_config = AIConfig(
            user_id=user_id,
            greeting_message="Hello! How can I help you today?",
            ai_personality=get_default_ai_personality(),
            voice_type="alice",
            response_language="en",
            max_conversation_turns=8  # Reduced for better performance
        )
        db.add(ai_config)
        db.commit()
        db.refresh(ai_config)
    return ai_config


@router.get("/sessions/{user_id}", response_model=PaginatedResponse[CallSessionResponse])
async def get_call_sessions_by_user(
    user_id: int,
    page: int = 1,
    size: int = 20,
    db: Session = Depends(get_db)
):
    """Get paginated call sessions for a specific user"""
    try:
        user = get_user_by_id(user_id, db)
        
        query = db.query(CallSession).filter(
            CallSession.user_id == user_id
        ).order_by(CallSession.start_time.desc())
        
        logger.info(f"Fetching call sessions for user {user_id} ({user.username})")
        return paginate(query, page, size)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching call sessions for user {user_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch call sessions"
        )


@router.get("/sessions", response_model=PaginatedResponse[CallSessionResponse])
async def get_all_call_sessions(
    page: int = 1,
    size: int = 20,
    db: Session = Depends(get_db)
):
    """Get all call sessions (admin view)"""
    try:
        query = db.query(CallSession).order_by(CallSession.start_time.desc())
        return paginate(query, page, size)
        
    except Exception as e:
        logger.error(f"Error fetching all call sessions: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch call sessions"
        )


@router.get("/{session_id}/interactions", response_model=PaginatedResponse[CallInteractionResponse])
async def get_call_interactions(
    session_id: int,
    page: int = 1,
    size: int = 50,
    db: Session = Depends(get_db)
):
    """Get paginated call interactions for a specific session"""
    try:
        session = db.query(CallSession).filter(CallSession.id == session_id).first()
        if not session:
            raise NotFoundException("Call session not found")
        
        query = db.query(CallInteraction).filter(
            CallInteraction.call_session_id == session_id
        ).order_by(CallInteraction.sequence_number)
        
        return paginate(query, page, size)
        
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        logger.error(f"Error fetching call interactions: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch call interactions"
        )


@router.get("/active-conversations")
async def get_active_conversations():
    """Get currently active conversations with performance metrics"""
    try:
        active_summary = {}
        total_processing_time = 0
        total_turns = 0
        
        for call_sid, conversation in active_conversations.items():
            duration_minutes = (datetime.utcnow() - conversation['start_time']).total_seconds() / 60
            
            avg_processing_time = 0
            if conversation['interactions']:
                processing_times = [
                    interaction.get('processing_time', 0) 
                    for interaction in conversation['interactions'][-5:]
                ]
                avg_processing_time = sum(processing_times) / len(processing_times) if processing_times else 0
            
            active_summary[call_sid] = {
                'user_id': conversation['user_id'],
                'username': conversation.get('username', 'Unknown'),
                'start_time': conversation['start_time'].isoformat(),
                'turn_count': conversation['turn_count'],
                'duration_minutes': round(duration_minutes, 2),
                'realtime_enabled': conversation.get('realtime_enabled', False),
                'call_type': conversation.get('call_type', 'customer_service'),
                'candidate_job_title': conversation.get('candidate_job_title'),
                'candidate_experience_years': conversation.get('candidate_experience_years'),
                'model_used': 'gpt-4o-realtime' if conversation.get('realtime_enabled') else 'gpt-4o-mini',
                'avg_response_time': round(avg_processing_time, 2),
                'unclear_count': conversation.get('last_unclear_count', 0)
            }
            
            total_processing_time += avg_processing_time
            total_turns += conversation['turn_count']
        
        avg_system_response_time = total_processing_time / len(active_conversations) if active_conversations else 0
        
        return {
            "active_calls_count": len(active_conversations),
            "realtime_connections_count": len(realtime_connections),
            "interview_calls_count": len([conv for conv in active_conversations.values() if conv.get('call_type') == 'interview']),
            "customer_service_calls_count": len([conv for conv in active_conversations.values() if conv.get('call_type') == 'customer_service']),
            "system_metrics": {
                "avg_response_time": round(avg_system_response_time, 2),
                "total_active_turns": total_turns,
                "performance_status": "optimal" if avg_system_response_time < 2.0 else "degraded"
            },
            "active_conversations": active_summary
        }
        
    except Exception as e:
        logger.error(f"Error fetching active conversations: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch active conversations"
        )


@router.get("/{session_id}/interview-results")
async def get_interview_results(
    session_id: int,
    db: Session = Depends(get_db)
):
    """Get interview results for a completed session"""
    try:
        session = db.query(CallSession).filter(CallSession.id == session_id).first()
        if not session:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Call session not found"
            )
        
        if not session.conversation_context:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No conversation data found for this session"
            )
        
        context_data = json.loads(session.conversation_context)
        
        if context_data.get('call_type') != 'interview':
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This session was not an interview call"
            )
        
        # Generate recommendation based on score
        score = session.score or context_data.get('interview_score', 0)
        if score >= 8.0:
            recommendation = "strong_hire"
            recommendation_text = "Strong hire - Excellent performance across all areas"
        elif score >= 6.5:
            recommendation = "hire"
            recommendation_text = "Hire - Good performance with minor areas for improvement"
        elif score >= 5.0:
            recommendation = "maybe"
            recommendation_text = "Maybe - Average performance, consider for junior roles or additional interviews"
        else:
            recommendation = "no_hire"
            recommendation_text = "No hire - Below expectations for this role"
        
        return {
            "session_id": session_id,
            "call_sid": session.call_sid,
            "candidate_job_title": context_data.get('candidate_job_title'),
            "candidate_experience_years": context_data.get('candidate_experience_years'),
            "interview_duration_minutes": round(context_data.get('duration_minutes', 0), 2),
            "total_questions": context_data.get('turn_count', 0),
            "final_score": score,
            "recommendation": recommendation,
            "recommendation_text": recommendation_text,
            "scoring_breakdown": {
                "technical_knowledge": "Evaluated based on depth of answers and technical terminology used",
                "communication_skills": "Assessed through clarity, confidence, and conversation flow",
                "problem_solving": "Analyzed through approach to challenges and solution methodology",
                "experience_relevance": "Matched against stated experience and role requirements"
            },
            "call_status": session.call_status,
            "call_duration_seconds": session.total_duration,
            "recording_url": session.audio_url if hasattr(session, 'audio_url') else None,
            "interview_completed_at": session.end_time.isoformat() if session.end_time else None
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching interview results for session {session_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch interview results"
        )


@router.post("/cleanup-realtime-connections")
async def cleanup_realtime_connections():
    """Manually cleanup unused realtime connections"""
    try:
        cleaned_users = []
        for user_id, connection in list(realtime_connections.items()):
            active_calls_for_user = [
                conv for conv in active_conversations.values() 
                if conv.get('user_id') == user_id
            ]
            
            if not active_calls_for_user:
                try:
                    await connection.close_realtime_connection()
                    del realtime_connections[user_id]
                    cleaned_users.append(user_id)
                except Exception as e:
                    logger.error(f"Error cleaning up realtime connection for user {user_id}: {e}")
        
        return {
            "message": f"Cleaned up {len(cleaned_users)} unused realtime connections",
            "cleaned_user_ids": cleaned_users,
            "remaining_connections": len(realtime_connections)
        }
        
    except Exception as e:
        logger.error(f"Error during cleanup: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to cleanup connections"
        )


@router.get("/performance-metrics")
async def get_performance_metrics(db: Session = Depends(get_db)):
    """Get system performance metrics with interview statistics"""
    try:
        from datetime import timedelta
        
        # Get recent call statistics
        recent_calls = db.query(CallSession).filter(
            CallSession.start_time >= datetime.utcnow() - timedelta(hours=24)
        ).all()
        
        # Separate interview and regular calls
        interview_calls = []
        regular_calls = []
        interview_scores = []
        
        for call in recent_calls:
            if call.conversation_context:
                context = json.loads(call.conversation_context)
                if context.get('call_type') == 'interview':
                    interview_calls.append(call)
                    # Collect scores for analysis
                    if call.score:
                        interview_scores.append(call.score)
                else:
                    regular_calls.append(call)
            else:
                regular_calls.append(call)
        
        # Calculate metrics
        total_calls = len(recent_calls)
        completed_calls = len([call for call in recent_calls if call.call_status == "completed"])
        avg_duration = sum([call.total_duration or 0 for call in recent_calls]) / total_calls if total_calls > 0 else 0
        
        # Interview specific metrics
        avg_interview_score = sum(interview_scores) / len(interview_scores) if interview_scores else 0
        
        # Get interaction performance
        recent_interactions = db.query(CallInteraction).join(CallSession).filter(
            CallSession.start_time >= datetime.utcnow() - timedelta(hours=24)
        ).all()
        
        avg_processing_time = sum([interaction.processing_time or 0 for interaction in recent_interactions]) / len(recent_interactions) if recent_interactions else 0
        
        return {
            "last_24h_metrics": {
                "total_calls": total_calls,
                "interview_calls": len(interview_calls),
                "customer_service_calls": len(regular_calls),
                "completed_calls": completed_calls,
                "completion_rate": round(completed_calls / total_calls * 100, 2) if total_calls > 0 else 0,
                "avg_call_duration_seconds": round(avg_duration, 2),
                "avg_ai_response_time": round(avg_processing_time, 2),
                "total_interactions": len(recent_interactions)
            },
            "interview_metrics": {
                "total_interviews": len(interview_calls),
                "avg_interview_score": round(avg_interview_score, 2),
                "score_distribution": {
                    "excellent_8_10": len([s for s in interview_scores if s >= 8]),
                    "good_6_8": len([s for s in interview_scores if 6 <= s < 8]),
                    "average_4_6": len([s for s in interview_scores if 4 <= s < 6]),
                    "poor_0_4": len([s for s in interview_scores if s < 4])
                },
                "scores": interview_scores  # Include raw scores for detailed analysis
            },
            "current_system_status": {
                "active_calls": len(active_conversations),
                "active_interviews": len([conv for conv in active_conversations.values() if conv.get('call_type') == 'interview']),
                "realtime_connections": len(realtime_connections),
                "system_health": "healthy" if avg_processing_time < 3.0 else "needs_attention"
            }
        }
        
    except Exception as e:
        logger.error(f"Error fetching performance metrics: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch performance metrics"
        )