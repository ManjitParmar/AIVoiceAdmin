import logging
import json
import asyncio
from typing import List, Dict, Optional
from app.config import settings
import time
from datetime import datetime

logger = logging.getLogger(__name__)

# Optional imports
try:
    from openai import OpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False
    logger.warning("OpenAI not available. Install with: pip install openai")

try:
    import websockets
    WEBSOCKETS_AVAILABLE = True
except ImportError:
    WEBSOCKETS_AVAILABLE = False
    logger.warning("WebSockets not available. Install with: pip install websockets")

class AIVoiceAssistant:
    def __init__(self):
        self.openai_client = None
        self.websocket = None
        self.connected = False
        if OPENAI_AVAILABLE and settings.openai_api_key:
            self.openai_client = OpenAI(api_key=settings.openai_api_key)
    
    async def connect_realtime(self) -> bool:
        """Connect to OpenAI Realtime API via WebSocket with optimized settings"""
        if not WEBSOCKETS_AVAILABLE or not settings.openai_api_key:
            logger.warning("WebSockets or OpenAI API key not available for realtime connection")
            return False
            
        try:
            headers = {
                "Authorization": f"Bearer {settings.openai_api_key}",
                "OpenAI-Beta": "realtime=v1"
            }
            
            self.websocket = await websockets.connect(
                "wss://api.openai.com/v1/realtime?model=gpt-4o-realtime-preview-2025-06-03",
                extra_headers=headers,
                ping_interval=20,  # Keep connection alive
                ping_timeout=10
            )
            
            # Enhanced session configuration for better speech recognition
            session_config = {
                "type": "session.update",
                "session": {
                    "modalities": ["text", "audio"],
                    "instructions": """You are a helpful AI voice assistant. Keep responses conversational, concise (1-2 sentences max for voice calls), and natural. 
                    Speak clearly and avoid complex words. If you don't understand something, ask for clarification politely.""",
                    "voice": "alloy",
                    "input_audio_format": "pcm16",
                    "output_audio_format": "pcm16",
                    "input_audio_transcription": {
                        "model": "whisper-1"
                    },
                    "turn_detection": {
                        "type": "server_vad",
                        "threshold": 0.5,
                        "prefix_padding_ms": 300,
                        "silence_duration_ms": 500
                    },
                    "temperature": 0.6,  # Slightly lower for more consistent responses
                    "max_response_output_tokens": 100  # Limit response length
                }
            }
            await self.websocket.send(json.dumps(session_config))
            self.connected = True
            logger.info("Successfully connected to OpenAI Realtime API with optimized settings")
            return True
            
        except Exception as e:
            logger.error(f"Failed to connect to Realtime API: {e}")
            self.connected = False
            return False
    
    async def send_text_message_realtime(self, text: str, context: str = "") -> str:
        """Send text message via Realtime API with faster timeout"""
        if not self.websocket or not self.connected:
            logger.warning("Realtime API not connected, attempting to connect...")
            connected = await self.connect_realtime()
            if not connected:
                raise Exception("Failed to establish realtime connection")
        
        try:
            # Simplified message content - avoid too much context for faster processing
            if context:
                # Keep context minimal and relevant
                message_content = f"Context: {context[:200]}...\n\nUser: {text}\n\nRespond briefly and naturally."
            else:
                message_content = text
            
            message = {
                "type": "conversation.item.create",
                "item": {
                    "type": "message",
                    "role": "user",
                    "content": [
                        {
                            "type": "input_text",
                            "text": message_content
                        }
                    ]
                }
            }
            await self.websocket.send(json.dumps(message))
            
            # Request response with specific constraints
            response_request = {
                "type": "response.create",
                "response": {
                    "modalities": ["text"],
                    "max_output_tokens": 80,  # Force shorter responses
                    "temperature": 0.6
                }
            }
            await self.websocket.send(json.dumps(response_request))
            
            # Listen for response with shorter timeout
            response_text = ""
            timeout_count = 0
            max_timeout = 15  # Reduced from 30 to 15 seconds
            
            while timeout_count < max_timeout:
                try:
                    message = await asyncio.wait_for(self.websocket.recv(), timeout=0.5)  # Faster polling
                    data = json.loads(message)
                    
                    if data.get("type") == "response.text.delta":
                        response_text += data.get("delta", "")
                    elif data.get("type") == "response.text.done":
                        final_text = data.get("text", response_text)
                        return self._clean_response(final_text if final_text else response_text)
                    elif data.get("type") == "error":
                        logger.error(f"Realtime API error: {data}")
                        raise Exception(f"Realtime API error: {data.get('error', {}).get('message', 'Unknown error')}")
                    elif data.get("type") == "response.done":
                        return self._clean_response(response_text if response_text else "I'm sorry, could you repeat that?")
                        
                except asyncio.TimeoutError:
                    timeout_count += 1
                    continue
                    
            # If we get here, we timed out
            logger.warning("Realtime API response timeout")
            return self._clean_response(response_text if response_text else "I'm sorry, could you repeat that more clearly?")
                    
        except Exception as e:
            logger.error(f"Realtime API communication error: {e}")
            self.connected = False
            raise Exception(f"Realtime API error: {str(e)}")
    
    def _clean_response(self, response: str) -> str:
        """Clean and optimize AI response for voice"""
        if not response:
            return "I'm sorry, could you repeat that?"
        
        # Remove excessive punctuation and formatting
        response = response.strip()
        
        # Limit response length for voice calls
        words = response.split()
        if len(words) > 25:  # Limit to ~25 words
            response = ' '.join(words[:25]) + "."
        
        # Replace complex phrases with simpler ones
        replacements = {
            "I apologize": "Sorry",
            "I understand": "Got it",
            "Could you please": "Can you",
            "I would be happy to": "I can",
            "In order to": "To"
        }
        
        for old, new in replacements.items():
            response = response.replace(old, new)
        
        return response
    
    def generate_ai_response(
        self, 
        user_input: str, 
        conversation_history: List[Dict], 
        ai_personality: str
    ) -> str:
        """Generate contextual AI response using standard chat completions (optimized)"""
        if not self.openai_client:
            return f"Got it. I heard '{user_input}'. How else can I help?"
        
        try:
            # Simplified system prompt for voice calls
            voice_optimized_personality = f"""You are a helpful voice assistant. Rules:
            - Keep responses under 20 words
            - Use simple, clear language
            - Be conversational and natural
            - If unclear, ask for clarification
            - Avoid complex explanations
            
            Personality: {ai_personality}"""
            
            # Build messages with limited context (last 3 interactions only)
            messages = [{"role": "system", "content": voice_optimized_personality}]
            
            # Add only recent conversation history
            for interaction in conversation_history[-3:]:
                if interaction.get('user_input'):
                    messages.append({"role": "user", "content": interaction['user_input']})
                if interaction.get('ai_response'):
                    messages.append({"role": "assistant", "content": interaction['ai_response']})
            
            # Add current user input
            messages.append({"role": "user", "content": user_input})
            
            # Optimized API call
            response = self.openai_client.chat.completions.create(
                model="gpt-4o-mini",  # Faster model for voice
                messages=messages,
                max_tokens=60,  # Reduced token limit
                temperature=0.7,
                timeout=8  # 8 second timeout
            )
            
            return self._clean_response(response.choices[0].message.content.strip())
            
        except Exception as e:
            logger.error(f"OpenAI Chat Completions Error: {e}")
            return f"I heard '{user_input[:20]}...'. Can you say that again more clearly?"

    async def generate_ai_response_realtime(
        self, 
        user_input: str, 
        conversation_history: List[Dict], 
        ai_personality: str
    ) -> str:
        """Generate AI response using Realtime API (optimized)"""
        try:
            # Build minimal context from conversation history
            context_parts = []
            
            if conversation_history:
                # Only use last interaction for context
                last_interaction = conversation_history[-1] if conversation_history else None
                if last_interaction and last_interaction.get('user_input'):
                    context_parts.append(f"Previous: User said '{last_interaction['user_input']}', You replied '{last_interaction.get('ai_response', '')}'")
            
            # Add personality as brief context
            context_parts.append(f"Be: {ai_personality[:100]}")
            
            context = " | ".join(context_parts)
            
            # Use realtime API
            response = await self.send_text_message_realtime(user_input, context)
            return response
            
        except Exception as e:
            logger.error(f"Realtime API error, falling back to standard API: {e}")
            # Fallback to standard API
            return self.generate_ai_response(user_input, conversation_history, ai_personality)

    def extract_intent(self, user_input: str) -> str:
        """Enhanced intent extraction with fuzzy matching"""
        if not user_input:
            return 'unclear'
            
        user_input_lower = user_input.lower().strip()
        
        # End call intents
        end_patterns = [
            'bye', 'goodbye', 'end call', 'hang up', 'thank you', 'thanks', 
            'that\'s all', 'done', 'finish', 'stop', 'quit'
        ]
        if any(pattern in user_input_lower for pattern in end_patterns):
            return 'end_call'
        
        # Repeat/clarification intents
        repeat_patterns = [
            'repeat', 'say again', 'didn\'t hear', 'didn\'t catch', 'what',
            'pardon', 'sorry', 'unclear', 'again please'
        ]
        if any(pattern in user_input_lower for pattern in repeat_patterns):
            return 'repeat'
            
        # Help intents
        help_patterns = ['help', 'support', 'assistance', 'how', 'can you']
        if any(pattern in user_input_lower for pattern in help_patterns):
            return 'help_request'
            
        # Check for very short or unclear input
        if len(user_input_lower) < 3 or user_input_lower in ['um', 'uh', 'er', 'ah']:
            return 'unclear'
            
        return 'general_inquiry'

    def handle_unclear_speech(self, confidence: float, speech_result: str) -> Optional[str]:
        """Handle unclear speech recognition with appropriate responses"""
        if confidence < 0.3:
            return "I didn't catch that clearly. Could you speak a bit louder and slower?"
        elif confidence < 0.5:
            if len(speech_result.strip()) < 3:
                return "I only heard a short sound. Could you repeat your question?"
            else:
                return f"I think you said '{speech_result}' but I'm not sure. Is that right?"
        elif not speech_result.strip():
            return "I didn't hear anything. Are you still there?"
        
        return None  # Speech was clear enough to process

    @property
    def is_available(self) -> bool:
        """Check if AI service is available"""
        return self.openai_client is not None
    
    @property
    def is_realtime_connected(self) -> bool:
        """Check if realtime connection is active"""
        return self.connected and self.websocket is not None
    
    async def close_realtime_connection(self):
        """Close WebSocket connection"""
        if self.websocket:
            try:
                await self.websocket.close()
                logger.info("Realtime WebSocket connection closed")
            except Exception as e:
                logger.error(f"Error closing realtime connection: {e}")
            finally:
                self.websocket = None
                self.connected = False