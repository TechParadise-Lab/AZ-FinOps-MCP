# Contributing to AZ FinOps MCP

Thank you for your interest in contributing to the Azure FinOps MCP Server!

## Getting Started

1. **Fork the repository** on GitHub
2. **Clone your fork** locally:
   ```bash
   git clone https://github.com/YOUR_USERNAME/AZ_FinOps_MCP.git
   cd AZ_FinOps_MCP
   ```
3. **Create a virtual environment**:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```
4. **Install dependencies**:
   ```bash
   pip install -e ".[dev]"
   ```
5. **Configure environment**:
   ```bash
   cp .env.example .env
   # Edit .env with your Azure credentials
   ```

## Development Workflow

### Running the Server

```bash
cd src
mcp dev finops_mcp/server.py
```

### Running Tests

```bash
pytest tests/ -v
```

### Linting

```bash
ruff check src/
ruff format src/
```

## Pull Request Guidelines

1. **Create a feature branch** from `main`:
   ```bash
   git checkout -b feature/your-feature-name
   ```

2. **Make your changes** and commit with clear messages:
   ```bash
   git commit -m "Add: description of your change"
   ```

3. **Write tests** for new features

4. **Update documentation** as needed

5. **Push and create a PR**:
   ```bash
   git push origin feature/your-feature-name
   ```

## Code Style

- Follow PEP 8 guidelines
- Use type hints for function parameters and return values
- Write docstrings for public functions and classes
- Keep functions focused and modular

## Security Guidelines

⚠️ **Important Security Practices**

- **Never commit credentials** or subscription IDs
- Use `.env.example` for configuration templates only
- Test with mock data when possible
- Report security vulnerabilities privately via GitHub Security Advisories

## Adding New Tools

1. Create your tool in `src/finops_mcp/tools/`
2. Register it in the appropriate `__init__.py`
3. Add tests in `tests/`
4. Document the tool in `README.md`

## Questions?

Open an issue on GitHub for questions or feature requests.

Thank you for contributing! 🎉
