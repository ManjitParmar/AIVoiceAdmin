import logging
from typing import Optional
from twilio.rest import Client
from twilio.twiml.voice_response import VoiceResponse, Gather
from app.config import settings

logger = logging.getLogger(__name__)

class TwilioService:
    def __init__(self):
        self.client = None
        if settings.twilio_account_sid and settings.twilio_auth_token:
            self.client = Client(settings.twilio_account_sid, settings.twilio_auth_token)
            logger.info("Twilio client initialized successfully")
        else:
            logger.warning("Twilio credentials not configured")

    def make_call(self, to_number: str, webhook_url: str) -> str:
        """Make an outgoing call with optimized settings"""
        if not self.client:
            raise Exception("Twilio client not initialized")
        
        try:
            call = self.client.calls.create(
                to=to_number,
                from_=settings.twilio_phone_number,
                url=webhook_url,
                method='POST',
                timeout=30,  # 30 second ring timeout
                record=True,  # Enable call recording
                recording_status_callback=f"{webhook_url.split('/webhook')[0]}/status-callback",
                recording_status_callback_method='POST'
            )
            
            logger.info(f"Call initiated: SID={call.sid}, To={to_number}")
            return call.sid
            
        except Exception as e:
            logger.error(f"Failed to make call to {to_number}: {e}")
            raise

    def create_gather_response(
        self, 
        prompt: str = "", 
        action_url: str = "", 
        voice: str = "alice",
        language: str = "en",
        timeout: int = 5,
        speech_timeout: int = 2,
        finish_on_key: str = "#",
        enhanced_speech: bool = True
    ) -> str:
        """Create optimized TwiML response with speech recognition"""
        
        response = VoiceResponse()
        
        # Enhanced gather configuration for better speech recognition
        gather = Gather(
            action=action_url,
            method='POST',
            timeout=timeout,
            speech_timeout=speech_timeout,
            finish_on_key=finish_on_key,
            # Enhanced speech recognition parameters
            enhanced=enhanced_speech,  # Use enhanced speech recognition
            speech_model='phone_call',  # Optimized for phone calls
            language=language,
            profanity_filter=False,  # Don't filter profanity to avoid false negatives
            partial_result_callback=None,  # Disable for faster processing
            # Input type prioritization
            input='speech dtmf',  # Accept both speech and DTMF
        )
        
        # Add prompt if provided
        if prompt:
            # Optimize prompt delivery
            gather.say(
                prompt, 
                voice=voice, 
                language=language,
                # Add SSML for better pronunciation if needed
            )
        else:
            # Add a brief pause to indicate listening
            gather.pause(length=1)
        
        response.append(gather)
        
        # Fallback if no input is received
        response.say(
            "I didn't hear anything. Please call back if you need assistance. Goodbye!",
            voice=voice,
            language=language
        )
        response.hangup()
        
        return str(response)

    def create_voice_response(
        self, 
        message: str, 
        voice: str = "alice",
        language: str = "en",
        hangup: bool = True
    ) -> str:
        """Create simple voice response with optimized speech settings"""
        
        response = VoiceResponse()
        
        # Use SSML for better speech quality if needed
        if self._needs_ssml_optimization(message):
            # Add SSML tags for common issues
            message = self._optimize_message_for_speech(message)
        
        response.say(
            message, 
            voice=voice, 
            language=language
        )
        
        if hangup:
            response.hangup()
            
        return str(response)

    def create_conference_response(
        self, 
        conference_name: str, 
        voice: str = "alice",
        language: str = "en"
    ) -> str:
        """Create conference call response"""
        
        response = VoiceResponse()
        
        response.say(
            f"Joining conference {conference_name}",
            voice=voice,
            language=language
        )
        
        response.dial().conference(
            conference_name,
            start_conference_on_enter=True,
            end_conference_on_exit=True
        )
        
        return str(response)

    def create_transfer_response(
        self, 
        transfer_number: str, 
        voice: str = "alice",
        language: str = "en"
    ) -> str:
        """Create call transfer response"""
        
        response = VoiceResponse()
        
        response.say(
            "Please hold while I transfer your call.",
            voice=voice,
            language=language
        )
        
        response.dial(
            transfer_number,
            timeout=30,
            caller_id=settings.twilio_phone_number
        )
        
        # Fallback if transfer fails
        response.say(
            "I'm sorry, the transfer failed. Please try calling back later.",
            voice=voice,
            language=language
        )
        response.hangup()
        
        return str(response)

    def _needs_ssml_optimization(self, message: str) -> bool:
        """Check if message needs SSML optimization"""
        # Check for common issues that benefit from SSML
        issues = [
            any(char.isdigit() for char in message),  # Contains numbers
            '$' in message or '€' in message,  # Contains currency
            any(word.isupper() and len(word) > 1 for word in message.split()),  # Contains acronyms
            '.' in message and not message.endswith('.'),  # Contains decimals/IPs
            '@' in message,  # Contains emails
            'www.' in message or 'http' in message,  # Contains URLs
        ]
        return any(issues)

    def _optimize_message_for_speech(self, message: str) -> str:
        """Optimize message using SSML for better speech synthesis"""
        
        # Basic SSML optimizations
        optimizations = [
            # Numbers and currency
            (r'\$(\d+)', r'<say-as interpret-as="currency" format="$">$1</say-as>'),
            (r'(\d{3}-\d{3}-\d{4})', r'<say-as interpret-as="telephone">$1</say-as>'),
            (r'(\d+)%', r'<say-as interpret-as="number">$1</say-as> percent'),
            
            # Common abbreviations
            ('API', '<say-as interpret-as="spell-out">API</say-as>'),
            ('URL', '<say-as interpret-as="spell-out">URL</say-as>'),
            ('AI', '<say-as interpret-as="spell-out">AI</say-as>'),
            
            # Add pauses for better comprehension
            (r'\.(\s+)', r'.<break time="500ms"/>'),
            (r',(\s+)', r',<break time="250ms"/>'),
        ]
        
        import re
        for pattern, replacement in optimizations:
            message = re.sub(pattern, replacement, message)
        
        # Wrap in SSML speak tag
        return f'<speak>{message}</speak>'

    def create_voicemail_response(
        self, 
        greeting: str = "Please leave a message after the beep.",
        voice: str = "alice",
        language: str = "en",
        max_length: int = 60,
        transcribe: bool = True
    ) -> str:
        """Create voicemail response with transcription"""
        
        response = VoiceResponse()
        
        response.say(greeting, voice=voice, language=language)
        
        response.record(
            max_length=max_length,
            transcribe=transcribe,
            transcribe_callback=f"{settings.webhook_base_url}/api/v1/calls/voicemail-transcription",
            finish_on_key='#',
            timeout=3,
            play_beep=True
        )
        
        response.say(
            "Thank you for your message. Goodbye!",
            voice=voice,
            language=language
        )
        response.hangup()
        
        return str(response)

    def create_menu_response(
        self, 
        menu_options: dict, 
        prompt: str = "Please select an option.",
        voice: str = "alice",
        language: str = "en"
    ) -> str:
        """Create interactive menu response"""
        
        response = VoiceResponse()
        
        gather = Gather(
            num_digits=1,
            timeout=10,
            action=f"{settings.webhook_base_url}/api/v1/calls/menu-selection",
            method='POST'
        )
        
        # Build menu prompt
        menu_text = prompt + " "
        for key, description in menu_options.items():
            menu_text += f"Press {key} for {description}. "
        
        gather.say(menu_text, voice=voice, language=language)
        response.append(gather)
        
        # Fallback
        response.say(
            "I didn't receive a selection. Please call back.",
            voice=voice,
            language=language
        )
        response.hangup()
        
        return str(response)

    def get_call_status(self, call_sid: str) -> Optional[dict]:
        """Get current call status and details"""
        if not self.client:
            return None
            
        try:
            call = self.client.calls(call_sid).fetch()
            return {
                'sid': call.sid,
                'status': call.status,
                'duration': call.duration,
                'from': call.from_,
                'to': call.to,
                'start_time': call.start_time,
                'end_time': call.end_time,
                'price': call.price,
                'direction': call.direction
            }
        except Exception as e:
            logger.error(f"Failed to get call status for {call_sid}: {e}")
            return None

    def hangup_call(self, call_sid: str) -> bool:
        """Hangup an active call"""
        if not self.client:
            return False
            
        try:
            call = self.client.calls(call_sid).update(status='completed')
            logger.info(f"Call {call_sid} hung up successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to hangup call {call_sid}: {e}")
            return False

    def get_call_recordings(self, call_sid: str) -> list:
        """Get recordings for a specific call"""
        if not self.client:
            return []
            
        try:
            recordings = self.client.recordings.list(call_sid=call_sid)
            return [{
                'sid': rec.sid,
                'uri': rec.uri,
                'duration': rec.duration,
                'date_created': rec.date_created,
                'status': rec.status
            } for rec in recordings]
        except Exception as e:
            logger.error(f"Failed to get recordings for call {call_sid}: {e}")
            return []

    @property
    def is_available(self) -> bool:
        """Check if Twilio service is available"""
        return self.client is not None

    def validate_phone_number(self, phone_number: str) -> bool:
        """Validate phone number format"""
        if not self.client:
            return False
            
        try:
            # Use Twilio's lookup service to validate
            lookup = self.client.lookups.phone_numbers(phone_number).fetch()
            return lookup.phone_number is not None
        except Exception as e:
            logger.warning(f"Phone number validation failed for {phone_number}: {e}")
            return False

    def get_account_usage(self) -> Optional[dict]:
        """Get account usage statistics"""
        if not self.client:
            return None
            
        try:
            usage = self.client.usage.records.list(limit=1)
            if usage:
                latest = usage[0]
                return {
                    'category': latest.category,
                    'usage': latest.usage,
                    'usage_unit': latest.usage_unit,
                    'price': latest.price,
                    'price_unit': latest.price_unit,
                    'start_date': latest.start_date,
                    'end_date': latest.end_date
                }
            return None
        except Exception as e:
            logger.error(f"Failed to get account usage: {e}")
            return None