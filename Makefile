.PHONY: install dev test clean docker-build docker-run

# Install dependencies
install:
	pip install -r requirements.txt

# Run development server
dev:
	python main.py

# Create database tables
create-db:
	python scripts/create_database.py

# Create admin user (usage: make create-admin USERNAME=admin EMAIL=admin@example.com PASSWORD=admin123)
create-admin:
	python scripts/create_admin_user.py $(USERNAME) $(EMAIL) $(PASSWORD)

# Run tests
test:
	pytest tests/ -v

# Clean cache files
clean:
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -delete

# Docker commands
docker-build:
	docker build -t ai-voice-assistant .

docker-run:
	docker-compose up -d

docker-stop:
	docker-compose down

# Format code
format:
	black app/ main.py scripts/
	isort app/ main.py scripts/

# Lint code
lint:
	flake8 app/ main.py scripts/
	mypy app/ main.py scripts/
