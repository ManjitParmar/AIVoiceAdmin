# AI Voice Assistant API

A comprehensive FastAPI-based AI Voice Assistant with Twilio integration, OpenAI-powered conversations, and MySQL database storage.

## Features

- 🎯 **User Authentication**: JWT-based authentication with admin roles
- 📞 **Voice Calls**: Twilio integration for incoming/outgoing calls
- 🤖 **AI Conversations**: OpenAI-powered contextual responses
- 📊 **Call Analytics**: Detailed call sessions and interaction tracking
- 🔧 **Configurable AI**: Customizable AI personality and voice settings
- 📄 **Pagination**: Efficient data retrieval with pagination
- 🛡️ **Error Handling**: Comprehensive error handling and logging
- 🐳 **Docker Support**: Containerized deployment

## Project Structure

\`\`\`
├── app/
│   ├── __init__.py
│   ├── config.py              # Configuration settings
│   ├── database.py            # Database setup and connection
│   ├── models/                # SQLAlchemy models
│   │   ├── __init__.py
│   │   ├── user.py
│   │   ├── call_session.py
│   │   ├── call_interaction.py
│   │   └── ai_config.py
│   ├── schemas/               # Pydantic schemas
│   │   ├── __init__.py
│   │   ├── user.py
│   │   ├── call_session.py
│   │   ├── call_interaction.py
│   │   ├── ai_config.py
│   │   └── common.py
│   ├── core/                  # Core utilities
│   │   ├── __init__.py
│   │   ├── security.py        # Authentication & security
│   │   ├── exceptions.py      # Custom exceptions
│   │   └── pagination.py      # Pagination utilities
│   ├── services/              # Business logic services
│   │   ├── __init__.py
│   │   ├── ai_service.py      # AI/OpenAI integration
│   │   ├── twilio_service.py  # Twilio integration
│   │   └── user_service.py    # User management
│   └── api/                   # API routes
│       ├── __init__.py
│       ├── auth.py            # Authentication endpoints
│       ├── calls.py           # Call management endpoints
│       ├── ai_config.py       # AI configuration endpoints
│       └── admin.py           # Admin endpoints
├── scripts/                   # Utility scripts
│   ├── create_database.py
│   └── create_admin_user.py
├── main.py                    # Application entry point
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── README.md
\`\`\`

## Installation

### Local Development

1. **Clone the repository**
   \`\`\`bash
   git clone <repository-url>
   cd ai-voice-assistant
   \`\`\`

2. **Install dependencies**
   \`\`\`bash
   pip install -r requirements.txt
   \`\`\`

3. **Set up environment variables**
   \`\`\`bash
   cp .env.example .env
   # Edit .env with your configuration
   \`\`\`

4. **Create database tables**
   \`\`\`bash
   python scripts/create_database.py
   \`\`\`

5. **Create an admin user**
   \`\`\`bash
   python scripts/create_admin_user.py admin admin@example.com admin123
   \`\`\`

6. **Run the application**
   \`\`\`bash
   python main.py
   \`\`\`

### Docker Deployment

1. **Build and run with Docker Compose**
   \`\`\`bash
   docker-compose up -d
   \`\`\`

2. **Create database tables**
   \`\`\`bash
   docker-compose exec app python scripts/create_database.py
   \`\`\`

3. **Create admin user**
   \`\`\`bash
   docker-compose exec app python scripts/create_admin_user.py admin admin@example.com admin123
   \`\`\`

## Configuration

### Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| `MYSQL_USER` | MySQL username | Yes |
| `MYSQL_PASSWORD` | MySQL password | Yes |
| `MYSQL_HOST` | MySQL host | Yes |
| `MYSQL_PORT` | MySQL port | No (default: 3306) |
| `MYSQL_DATABASE` | MySQL database name | Yes |
| `SECRET_KEY` | JWT secret key | Yes |
| `OPENAI_API_KEY` | OpenAI API key | No |
| `TWILIO_ACCOUNT_SID` | Twilio Account SID | No |
| `TWILIO_AUTH_TOKEN` | Twilio Auth Token | No |
| `TWILIO_PHONE_NUMBER` | Twilio phone number | No |
| `WEBHOOK_BASE_URL` | Base URL for webhooks | No |
| `DEBUG` | Enable debug mode | No (default: False) |

## API Endpoints

### Authentication
- `POST /api/v1/auth/register` - Register new user
- `POST /api/v1/auth/login` - User login
- `GET /api/v1/auth/me` - Get current user info

### Calls
- `POST /api/v1/calls/start` - Start outgoing call
- `POST /api/v1/calls/webhook` - Twilio webhook handler
- `POST /api/v1/calls/process_speech` - Process speech input
- `GET /api/v1/calls/sessions` - Get call sessions (paginated)
- `GET /api/v1/calls/{session_id}/interactions` - Get call interactions (paginated)

### AI Configuration
- `GET /api/v1/ai-config/` - Get AI configuration
- `PUT /api/v1/ai-config/` - Update AI configuration

### Admin
- `GET /api/v1/admin/users` - Get all users (admin only)
- `GET /api/v1/admin/call-sessions` - Get all call sessions (admin only)
- `POST /api/v1/admin/create-demo-data` - Create demo data (admin only)

## Usage

### Making a Call

1. **Register/Login** to get an access token
2. **Configure AI settings** (optional)
3. **Start a call** using the `/calls/start` endpoint
4. **Handle webhooks** - Twilio will send webhooks to your configured URL

### Webhook Setup

For Twilio webhooks to work, you need to:

1. **Set up ngrok** (for local development):
   \`\`\`bash
   ngrok http 8080
   \`\`\`

2. **Update webhook URL** in your environment:
   \`\`\`bash
   WEBHOOK_BASE_URL=https://your-ngrok-url.ngrok-free.app
   \`\`\`

3. **Configure Twilio** to use your webhook URLs

## Development

### Code Formatting
\`\`\`bash
make format
\`\`\`

### Linting
\`\`\`bash
make lint
\`\`\`

### Running Tests
\`\`\`bash
make test
\`\`\`

## Production Deployment

1. **Use environment-specific configuration**
2. **Set up proper CORS origins**
3. **Use a production WSGI server** (e.g., Gunicorn)
4. **Set up SSL/TLS**
5. **Configure proper logging**
6. **Set up monitoring and health checks**

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## License

This project is licensed under the MIT License.
