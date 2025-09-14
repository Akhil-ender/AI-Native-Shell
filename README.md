# AI-Native Linux Shell

A smart shell that translates natural language commands into Linux commands using AI, with built-in safety features and risk assessment.

## 🌟 Features

- **Natural Language to Command Translation**: Convert plain English requests to Linux commands
- **AI-Powered with Ollama Integration**: Uses local LLMs for intelligent command generation
- **Safety-First Design**: Risk classification and warning system for dangerous commands
- **Dry-Run Mode**: Test commands safely before execution
- **Command History**: SQLite-based history with search functionality
- **Command Explanations**: Detailed breakdowns of what commands do
- **Fallback Pattern Matching**: Works even when AI is unavailable

## 🚀 Quick Start

### Prerequisites

1. **Python 3.7+**
2. **Ollama** (recommended for AI features)
   ```bash
   # Install Ollama
   curl -fsSL https://ollama.ai/install.sh | sh
   
   # Start Ollama
   ollama serve
   
   # Pull recommended model
   ollama pull llama3.2:3b
   ```

### Installation

1. Clone or download the project:
   ```bash
   git clone <repository-url>
   cd AI_Native_Shell
   ```

2. Install Python dependencies:
   ```bash
   pip install requests
   ```

3. Run the shell:
   ```bash
   python ai_shell.py
   ```

## 💬 Usage Examples

### Natural Language Commands (with Ollama)
```
ai-shell> create a user named alice and give her admin privileges
🟡 Suggestion 1 (70% confidence):
   Command: sudo adduser alice && sudo usermod -aG sudo alice
   Explanation: Creates a new user 'alice' and adds her to the sudo group for admin privileges
   ⚠️  Warnings:
      • This will run with administrator privileges

ai-shell> show me files in the documents folder
🟢 Suggestion 1 (80% confidence):
   Command: ls -la ~/Documents
   Explanation: Lists all files in the Documents directory with detailed information

ai-shell> install nginx web server
🟡 Suggestion 1 (75% confidence):
   Command: sudo apt update && sudo apt install nginx
   Explanation: Updates package lists and installs the nginx web server
```

### Special Commands
```bash
ai-shell> explain sudo apt update && apt install nginx
📖 Command Explanation:
sudo: Execute with administrator privileges
apt: Command
update: Parameter
&&: Execute next command only if previous succeeds
apt: Command
install: Parameter
nginx: Parameter

ai-shell> history nginx
🔍 History Search Results for 'nginx':
  2025-01-15 14:30 | sudo apt update && sudo apt install nginx
  2025-01-15 14:25 | systemctl status nginx

ai-shell> toggle dry-run
🔒 Dry-run mode: OFF
```

## 🛡️ Safety Features

### Risk Classification System

- **🟢 Safe**: Basic commands like `ls`, `ps`, `pwd`
- **🟡 Moderate**: Commands requiring privileges like `sudo`, `chmod`
- **🔴 Dangerous**: Destructive commands like `rm -rf /`, `dd if=/dev/zero`

### Safety Mechanisms

1. **Dry-run mode**: Enabled by default, shows what would execute without running
2. **Risk warnings**: Clear warnings for potentially dangerous operations
3. **Confirmation prompts**: Dangerous commands require explicit confirmation
4. **Command timeouts**: 30-second timeout prevents hanging processes

## 🏗️ Architecture

### Core Components

- **`NLToCommandTranslator`**: Converts natural language to shell commands
- **`CommandClassifier`**: Assesses risk levels and generates warnings
- **`OllamaClient`**: Handles communication with local Ollama AI
- **`HistoryManager`**: SQLite-based command history with search
- **`CommandExplainer`**: Provides detailed command explanations
- **`AIShell`**: Main interface coordinating all components

### AI Integration

- **Primary**: Ollama API with `llama3.2:3b` model (configurable)
- **Fallback**: Pattern matching for basic commands when AI unavailable
- **Safety**: AI trained with safety prompts to avoid generating dangerous commands

## 📁 Project Structure

```
AI_Native_Shell/
├── ai_shell.py           # Main application
├── ai_shell_history.db   # SQLite history database (auto-created)
└── README.md            # This file
```

## ⚙️ Configuration

### Ollama Settings

Default configuration in `OllamaClient`:
- **Base URL**: `http://localhost:11434`
- **Model**: `llama3.2:3b`
- **Temperature**: 0.1 (for consistent command generation)

### Customization

You can modify the AI behavior by editing the `system_prompt` in `NLToCommandTranslator`:

```python
# Example: Add support for different Linux distributions
self.system_prompt = """
Your custom system prompt here...
For package management, assume CentOS/RHEL (use yum/dnf)
...
"""
```

## 🔧 Advanced Usage

### Pattern Matching Fallbacks

When Ollama is unavailable, the shell uses regex patterns:

```python
fallback_patterns = {
    r'list.*files': "ls -la",
    r'show.*processes': "ps aux",
    r'install.*(\w+)': lambda m: f"sudo apt update && sudo apt install {m.group(1)}",
    # Add your own patterns here
}
```

### Command History Search

The history database stores:
- Timestamp
- Original user input
- Generated command
- Exit code
- Command output

Search with: `history <query>`

## 🚨 Security Considerations

### Safety Features
- Commands are classified by risk level before execution
- Dangerous patterns are detected and flagged
- User confirmation required for high-risk operations
- Dry-run mode prevents accidental execution

### Limitations
- AI model may occasionally generate unsafe commands despite safety prompts
- Pattern matching fallback has limited command coverage
- Local execution only - no remote command capabilities

## 🤝 Contributing

### Adding New Features

1. **New Command Patterns**: Add to `fallback_patterns` in `NLToCommandTranslator`
2. **Risk Classifications**: Update patterns in `CommandClassifier`
3. **Command Explanations**: Extend logic in `CommandExplainer`

### Development Setup

```bash
# Development dependencies
pip install requests sqlite3

# Run with debug output
python -v ai_shell.py
```

## 📝 License

This project is open source. Please review the license file for terms and conditions.

## 🆘 Troubleshooting

### Common Issues

**Ollama Connection Errors**
```bash
# Check if Ollama is running
curl http://localhost:11434/api/version

# Start Ollama
ollama serve

# Check available models
ollama list
```

**Permission Errors**
```bash
# Make script executable
chmod +x ai_shell.py

# Check Python path
which python3
```

**Database Issues**
```bash
# Remove corrupted history database
rm ai_shell_history.db
# Will be recreated on next run
```

### Getting Help

1. Use `help` command in the shell for usage examples
2. Check Ollama logs: `ollama logs`
3. Enable dry-run mode to test commands safely
4. Use `explain <command>` to understand generated commands

## 🎯 Future Enhancements

- **Multi-shell support**: bash, zsh, fish compatibility
- **Cloud AI integration**: OpenAI, Anthropic API support
- **Plugin system**: Extensible command handlers
- **Context awareness**: Remember previous commands and state
- **Auto-completion**: Smart suggestions as you type
- **Remote execution**: Secure command execution on remote servers

---

**Note**: This is an MVP (Minimum Viable Product) focused on core functionality. The AI model may not handle all edge cases perfectly, and the safety features, while comprehensive, should not be considered foolproof. Always review generated commands before execution in production environments.
# AI-Native-Shell
