# Gemini AI-Powered Odoo ERP System

A custom ERP system built on Odoo Community Edition 17, enhanced with Google Gemini AI integration for intelligent automation, decision-making capabilities, and smart workflows.

## Features

- **AI-Powered Automation**: Automatic analysis of sales orders, CRM leads, and business events
- **Intelligent Chat Interface**: Direct interaction with AI within the Odoo interface
- **Smart Insights**: Automated reporting and predictive analytics
- **Event-Driven AI**: Configurable AI responses to business events
- **Enterprise Security**: GDPR compliance, data anonymization, and audit trails

## Quick Start

### Prerequisites

- Docker and Docker Compose
- Git
- At least 4GB RAM available for containers

### Development Setup

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd gemini-odoo-erp
   ```

2. **Configure environment**
   ```bash
   cp .env.example .env
   # Edit .env file with your API keys and configuration
   ```

3. **Start development environment**
   
   On Windows:
   ```cmd
   scripts\start-dev.bat
   ```
   
   On Linux/Mac:
   ```bash
   ./scripts/start-dev.sh
   ```

4. **Access the system**
   - Odoo: http://localhost:8069
   - PgAdmin: http://localhost:5050
   - Default admin credentials: admin / admin_password

### Production Setup

1. **Use production Docker Compose**
   ```bash
   docker-compose up -d
   ```

2. **Configure SSL/TLS** (recommended for production)

## Project Structure

```
├── custom_addons/          # Custom Odoo modules
│   ├── ai_gemini/         # Main AI integration module
│   └── README.md
├── config/                # Odoo configuration files
│   └── odoo.conf
├── scripts/               # Development and deployment scripts
├── docker-compose.yml     # Production Docker setup
├── docker-compose.dev.yml # Development Docker setup
├── Dockerfile.dev         # Development Docker image
└── .env.example          # Environment configuration template
```

## Development Workflow

### Branching Strategy

- `main`: Production-ready code
- `development`: Integration branch for features
- `feature/*`: Feature development branches

### Adding New Features

1. Create feature branch from development
   ```bash
   git checkout development
   git checkout -b feature/your-feature-name
   ```

2. Develop and test your feature

3. Create pull request to development branch

4. After review, merge to development

5. Deploy to production from main branch

## AI Integration

### Gemini API Setup

1. Get API key from Google AI Studio
2. Add to `.env` file:
   ```
   GEMINI_API_KEY=your_api_key_here
   ```

### Custom AI Modules

The system includes several AI-powered modules:

- **ai_gemini**: Core AI integration and client
- **ai_gemini_chat**: Chat interface for user interaction
- **ai_gemini_insights**: Automated insights and reporting
- **ai_gemini_security**: Security and compliance features

## Configuration

### Environment Variables

Key configuration options in `.env`:

- `GEMINI_API_KEY`: Google Gemini API key
- `POSTGRES_PASSWORD`: Database password
- `ODOO_ADMIN_PASSWORD`: Odoo admin password
- `LOG_LEVEL`: Logging level (info, debug, warning, error)

### Odoo Configuration

Main configuration in `config/odoo.conf`:

- Database connection settings
- Addons path configuration
- Development mode settings
- Security configuration

## Security

### Data Privacy

- Automatic PII anonymization before AI processing
- GDPR compliance features
- Configurable data retention policies
- Comprehensive audit logging

### Access Control

- Role-based AI feature access
- API key encryption and rotation
- Secure HTTPS connections
- Input validation and sanitization

## Monitoring and Logging

### Health Monitoring

- API availability checks every 30 seconds
- System uptime monitoring (99.5% target)
- Performance metrics tracking
- Error rate monitoring and alerting

### Logging

- Comprehensive audit trails for AI operations
- 90-day log retention policy
- Structured JSON logging format
- Centralized log aggregation

## Troubleshooting

### Common Issues

1. **Container startup fails**
   - Check Docker is running
   - Verify port availability (8069, 5432)
   - Check .env file configuration

2. **Database connection errors**
   - Ensure PostgreSQL container is healthy
   - Verify database credentials in .env
   - Check network connectivity between containers

3. **AI features not working**
   - Verify Gemini API key is valid
   - Check API rate limits
   - Review AI module installation

### Useful Commands

```bash
# View container logs
docker-compose logs -f web

# Reset database
./scripts/reset-db.sh  # Linux/Mac
scripts\reset-db.bat   # Windows

# Access Odoo shell
docker-compose exec web odoo shell -d postgres

# Database backup
docker-compose exec db pg_dump -U odoo postgres > backup.sql
```

## Contributing

1. Fork the repository
2. Create feature branch
3. Make changes with tests
4. Submit pull request
5. Ensure CI/CD passes

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

For support and questions:

- Create an issue in the repository
- Check the troubleshooting section
- Review Odoo documentation for core ERP features
- Consult Google Gemini API documentation for AI features