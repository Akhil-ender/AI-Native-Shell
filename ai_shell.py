#!/usr/bin/env python3
"""
AI-Native Linux Shell - Core Implementation
MVP version focusing on natural language to command translation with safety
"""

import os
import re
import json
import sqlite3
import subprocess
import requests
from datetime import datetime
from dataclasses import dataclass
from typing import List, Dict, Optional, Tuple
from enum import Enum

class RiskLevel(Enum):
    SAFE = "safe"
    MODERATE = "moderate" 
    DANGEROUS = "dangerous"

@dataclass
class CommandSuggestion:
    command: str
    explanation: str
    risk_level: RiskLevel
    confidence: float
    warnings: List[str]

@dataclass
class HistoryEntry:
    timestamp: datetime
    user_input: str
    command: str
    exit_code: int
    output: str

class CommandClassifier:
    """Classifies commands by risk level and provides explanations"""
    
    def __init__(self):
        # Dangerous patterns that should trigger warnings
        self.dangerous_patterns = [
            r'rm\s+-rf\s+/',  # rm -rf /
            r'sudo\s+rm\s+-rf',  # sudo rm -rf
            r'>\s*/dev/sd[a-z]',  # writing to disk devices
            r'dd\s+if=.*of=/dev/',  # dd to devices
            r'chmod\s+-R\s+777',  # recursive 777 permissions
            r'chown\s+-R.*/',  # recursive ownership changes
            r'killall\s+-9',  # force kill all processes
            r'service.*stop',  # stopping services
            r'systemctl.*stop',  # stopping systemd services
            r'iptables\s+-F',  # flushing firewall rules
        ]
        
        # Moderate risk patterns
        self.moderate_patterns = [
            r'sudo',  # any sudo command
            r'chmod',  # permission changes
            r'chown',  # ownership changes
            r'mv\s+.*/',  # moving files
            r'cp\s+-r',  # recursive copy
            r'git\s+reset\s+--hard',  # git reset
            r'npm\s+install\s+-g',  # global npm install
            r'pip\s+install',  # pip install
        ]
    
    def classify_command(self, command: str) -> RiskLevel:
        """Classify command risk level"""
        command_lower = command.lower()
        
        for pattern in self.dangerous_patterns:
            if re.search(pattern, command_lower):
                return RiskLevel.DANGEROUS
                
        for pattern in self.moderate_patterns:
            if re.search(pattern, command_lower):
                return RiskLevel.MODERATE
                
        return RiskLevel.SAFE
    
    def get_warnings(self, command: str) -> List[str]:
        """Get specific warnings for a command"""
        warnings = []
        command_lower = command.lower()
        
        if 'rm -rf' in command_lower:
            warnings.append("This will permanently delete files without confirmation")
        if 'sudo' in command_lower:
            warnings.append("This will run with administrator privileges")
        if '> /dev/' in command_lower:
            warnings.append("This writes directly to a device - can cause data loss")
        if 'chmod 777' in command_lower:
            warnings.append("This gives full permissions to everyone - security risk")
            
        return warnings

class OllamaClient:
    """Client for interacting with Ollama API"""
    
    def __init__(self, base_url: str = "http://localhost:11434", model: str = "llama3.2:3b"):
        self.base_url = base_url
        self.model = model
    
    def is_available(self) -> bool:
        """Check if Ollama is running and accessible"""
        try:
            response = requests.get(f"{self.base_url}/api/version", timeout=5)
            return response.status_code == 200
        except:
            return False
    
    def generate(self, prompt: str, system_prompt: str = None) -> str:
        """Generate response using Ollama"""
        try:
            payload = {
                "model": self.model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.1,  # Low temperature for consistent command generation
                    "top_p": 0.9,
                    "num_predict": 256
                }
            }
            
            if system_prompt:
                payload["system"] = system_prompt
            
            response = requests.post(
                f"{self.base_url}/api/generate",
                json=payload,
                timeout=30
            )
            
            if response.status_code == 200:
                return response.json().get("response", "").strip()
            else:
                raise Exception(f"Ollama API error: {response.status_code}")
                
        except Exception as e:
            raise Exception(f"Failed to connect to Ollama: {e}")

class NLToCommandTranslator:
    """Translates natural language to shell commands using Ollama"""
    
    def __init__(self):
        self.ollama = OllamaClient()
        self.fallback_patterns = self._get_fallback_patterns()
        
        # System prompt for command generation
        self.system_prompt =  """
        You are an expert Linux system administrator and shell command generator. Your job is to translate natural language requests into safe, accurate Linux commands.

        CRITICAL RULES:
        1. ONLY generate Linux shell commands - no explanations, no markdown, no extra text
        2. Generate ONLY the command itself, nothing else
        3. Always prefer safe, standard commands over dangerous alternatives
        4. For package management, assume Ubuntu/Debian (use apt)
        5. Use relative paths or ~ for home directory operations
        6. If the request is ambiguous, generate the most common/safe interpretation
        7. If you cannot generate a safe command, respond with exactly: "CANNOT_GENERATE"

        DIRECTORY AND FILE OPERATION RULES:
        - Use "mkdir -p" to create directories (creates parent directories if needed)
        - Use "~/" or relative paths instead of absolute /home/username paths
        - For "documents" folder, use "~/Documents" (capital D) or "documents" (lowercase) based on context
        - Always use -p flag with mkdir to avoid "No such file or directory" errors
        - Use relative paths when working in current directory context

        EXAMPLES:
        User: "create user alice with admin privileges"
        Response: sudo adduser alice && sudo usermod -aG sudo alice

        User: "list files in current directory"
        Response: ls -la

        User: "create folder test in documents"
        Response: mkdir -p ~/Documents/test

        User: "create directory called backup in my home folder"
        Response: mkdir -p ~/backup

        User: "make a new folder projects"
        Response: mkdir -p projects

        User: "install nginx"
        Response: sudo apt update && sudo apt install nginx

        User: "show running processes"
        Response: ps aux

        User: "make script.sh executable"
        Response: chmod +x script.sh

        User: "copy file.txt to backup folder"
        Response: cp file.txt ~/backup/

        User: "delete everything on the system"
        Response: CANNOT_GENERATE 
        """
        
    def _get_fallback_patterns(self):
        """Fallback patterns for when Ollama is unavailable"""
        return {
            r'list.*files': "ls -la",
            r'show.*processes': "ps aux",
            r'show.*disk.*usage': "df -h",
            r'show.*memory': "free -h",
            r'install.*(\w+)': lambda m: f"sudo apt update && sudo apt install {m.group(1)}",
            r'create.*user.*(\w+)': lambda m: f"sudo adduser {m.group(1)}",
            r'make.*(\S+).*executable': lambda m: f"chmod +x {m.group(1)}",
        }
    
    def translate(self, user_input: str) -> List[CommandSuggestion]:
        """Translate natural language to command suggestions"""
        suggestions = []
        
        # Try Ollama first
        if self.ollama.is_available():
            try:
                suggestions = self._translate_with_ollama(user_input)
            except Exception as e:
                print(f"⚠️  Ollama error: {e}")
                print("Falling back to pattern matching...")
                suggestions = self._translate_with_patterns(user_input)
        else:
            print("⚠️  Ollama not available, using pattern matching fallback")
            suggestions = self._translate_with_patterns(user_input)
        
        return suggestions if suggestions else [self._no_match_suggestion()]
    
    def _translate_with_ollama(self, user_input: str) -> List[CommandSuggestion]:
        """Use Ollama to translate natural language"""
        try:
            # Generate command using Ollama
            command = self.ollama.generate(user_input, self.system_prompt)
            
            # Check if Ollama couldn't generate a safe command
            if command == "CANNOT_GENERATE" or not command.strip():
                return [CommandSuggestion(
                    command="",
                    explanation="This request seems too risky or unclear to generate a command",
                    risk_level=RiskLevel.SAFE,
                    confidence=0.0,
                    warnings=["Request rejected for safety reasons"]
                )]
            
            # Validate and classify the generated command
            command = command.strip()
            classifier = CommandClassifier()
            risk_level = classifier.classify_command(command)
            warnings = classifier.get_warnings(command)
            
            # Generate explanation using Ollama
            explanation = self._generate_explanation(command)
            
            # Calculate confidence based on command structure and risk
            confidence = self._calculate_confidence(command, user_input)
            
            suggestion = CommandSuggestion(
                command=command,
                explanation=explanation,
                risk_level=risk_level,
                confidence=confidence,
                warnings=warnings
            )
            
            return [suggestion]
            
        except Exception as e:
            raise Exception(f"Ollama translation failed: {e}")
    
    def _generate_explanation(self, command: str) -> str:
        """Generate explanation for a command using Ollama"""
        try:
            explanation_prompt = f"""Explain this Linux command in simple terms (1-2 sentences max):

Command: {command}

Provide a brief, user-friendly explanation of what this command does."""
            
            explanation = self.ollama.generate(explanation_prompt)
            return explanation if explanation else f"Executes: {command}"
        except:
            return f"Executes: {command}"
    
    def _calculate_confidence(self, command: str, user_input: str) -> float:
        """Calculate confidence score for generated command"""
        confidence = 0.7  # Base confidence
        
        # Increase confidence for common commands
        common_commands = ['ls', 'cd', 'ps', 'df', 'free', 'pwd', 'whoami']
        if any(cmd in command for cmd in common_commands):
            confidence += 0.1
        
        # Decrease confidence for complex commands
        if '&&' in command or '||' in command or '|' in command:
            confidence -= 0.1
        
        # Decrease confidence for very dangerous commands
        if 'rm -rf' in command or 'dd if=' in command:
            confidence -= 0.3
        
        return max(0.1, min(1.0, confidence))
    
    def _translate_with_patterns(self, user_input: str) -> List[CommandSuggestion]:
        """Fallback pattern matching when Ollama is unavailable"""
        user_input_lower = user_input.lower()
        
        for pattern, command_template in self.fallback_patterns.items():
            match = re.search(pattern, user_input_lower)
            if match:
                try:
                    if callable(command_template):
                        command = command_template(match)
                    else:
                        command = command_template
                    
                    classifier = CommandClassifier()
                    risk_level = classifier.classify_command(command)
                    warnings = classifier.get_warnings(command)
                    
                    suggestion = CommandSuggestion(
                        command=command,
                        explanation=f"Pattern match: {command}",
                        risk_level=risk_level,
                        confidence=0.6,  # Lower confidence for pattern matching
                        warnings=warnings
                    )
                    return [suggestion]
                except:
                    continue
        
        return []
    
    def _no_match_suggestion(self) -> CommandSuggestion:
        """Return suggestion when no command could be generated"""
        return CommandSuggestion(
            command="",
            explanation="I couldn't understand that request. Try being more specific like 'list files', 'install nginx', or 'show disk usage'",
            risk_level=RiskLevel.SAFE,
            confidence=0.0,
            warnings=[]
        )

class CommandExplainer:
    """Provides detailed explanations of shell commands"""
    
    def explain_command(self, command: str) -> str:
        """Provide detailed explanation of a command"""
        parts = command.split()
        if not parts:
            return "Empty command"
        
        explanations = []
        i = 0
        
        while i < len(parts):
            part = parts[i]
            
            # Handle common command patterns
            if part == 'sudo':
                explanations.append("sudo: Execute with administrator privileges")
            elif part == 'apt' and i + 1 < len(parts):
                if parts[i + 1] == 'update':
                    explanations.append("apt update: Refresh package information")
                    i += 1
                elif parts[i + 1] == 'install':
                    explanations.append("apt install: Install software packages")
                    i += 1
                elif parts[i + 1] == 'upgrade':
                    explanations.append("apt upgrade: Update installed packages")
                    i += 1
            elif part == 'systemctl' and i + 1 < len(parts):
                action = parts[i + 1] if i + 1 < len(parts) else ""
                explanations.append(f"systemctl {action}: {action.capitalize()} system service")
                i += 1
            elif part.startswith('-'):
                explanations.append(f"{part}: Command option/flag")
            elif part == '&&':
                explanations.append("&&: Execute next command only if previous succeeds")
            elif part == '||':
                explanations.append("||: Execute next command only if previous fails")
            else:
                explanations.append(f"{part}: {'Parameter' if i > 0 else 'Command'}")
            
            i += 1
        
        return "\n".join(explanations)

class HistoryManager:
    """Manages command history with AI-powered search"""
    
    def __init__(self, db_path: str = "ai_shell_history.db"):
        self.db_path = db_path
        self._init_db()
    
    def _init_db(self):
        """Initialize SQLite database for history"""
        conn = sqlite3.connect(self.db_path)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT,
                user_input TEXT,
                command TEXT,
                exit_code INTEGER,
                output TEXT
            )
        """)
        conn.commit()
        conn.close()
    
    def add_entry(self, user_input: str, command: str, exit_code: int, output: str):
        """Add command to history"""
        conn = sqlite3.connect(self.db_path)
        conn.execute(
            "INSERT INTO history (timestamp, user_input, command, exit_code, output) VALUES (?, ?, ?, ?, ?)",
            (datetime.now().isoformat(), user_input, command, exit_code, output)
        )
        conn.commit()
        conn.close()
    
    def search_history(self, query: str) -> List[HistoryEntry]:
        """Search command history"""
        conn = sqlite3.connect(self.db_path)
        
        # Simple text search - in production would use semantic search
        cursor = conn.execute(
            """SELECT timestamp, user_input, command, exit_code, output 
               FROM history 
               WHERE user_input LIKE ? OR command LIKE ?
               ORDER BY timestamp DESC LIMIT 10""",
            (f"%{query}%", f"%{query}%")
        )
        
        results = []
        for row in cursor.fetchall():
            results.append(HistoryEntry(
                timestamp=datetime.fromisoformat(row[0]),
                user_input=row[1],
                command=row[2],
                exit_code=row[3],
                output=row[4]
            ))
        
        conn.close()
        return results

class AIShell:
    """Main AI Shell interface"""
    
    def __init__(self):
        self.translator = NLToCommandTranslator()
        self.explainer = CommandExplainer()
        self.history = HistoryManager()
        self.dry_run_mode = True  # Start in safe mode
    
    def process_input(self, user_input: str):
        """Process user input and provide command suggestions"""
        # Handle special commands
        if user_input.startswith('explain '):
            command = user_input[8:]  # Remove 'explain '
            explanation = self.explainer.explain_command(command)
            print(f"\n📖 Command Explanation:\n{explanation}\n")
            return
        
        if user_input.startswith('history '):
            query = user_input[8:]  # Remove 'history '
            results = self.history.search_history(query)
            print(f"\n🔍 History Search Results for '{query}':")
            for entry in results:
                print(f"  {entry.timestamp.strftime('%Y-%m-%d %H:%M')} | {entry.command}")
            print()
            return
        
        if user_input == 'toggle dry-run':
            self.dry_run_mode = not self.dry_run_mode
            status = "ON" if self.dry_run_mode else "OFF"
            print(f"\n🔒 Dry-run mode: {status}\n")
            return
        
        # Translate natural language to commands
        suggestions = self.translator.translate(user_input)
        
        if not suggestions or not suggestions[0].command:
            print(f"\n❓ {suggestions[0].explanation}\n" if suggestions else "\n❓ I couldn't understand that request.\n")
            return
        
        # Show suggestions
        for i, suggestion in enumerate(suggestions):
            self._display_suggestion(i + 1, suggestion)
        
        # Get user choice
        if suggestions[0].command:
            choice = input("\nChoose action: [e]xecute, [m]odify, [x]plain, [c]ancel: ").lower()
            
            if choice == 'e':
                self._execute_command(suggestions[0], user_input)
            elif choice == 'm':
                modified = input("Enter modified command: ")
                if modified:
                    modified_suggestion = CommandSuggestion(
                        command=modified,
                        explanation="User-modified command",
                        risk_level=CommandClassifier().classify_command(modified),
                        confidence=1.0,
                        warnings=CommandClassifier().get_warnings(modified)
                    )
                    self._execute_command(modified_suggestion, user_input)
            elif choice == 'x':
                explanation = self.explainer.explain_command(suggestions[0].command)
                print(f"\n📖 Detailed Explanation:\n{explanation}\n")
    
    def _display_suggestion(self, num: int, suggestion: CommandSuggestion):
        """Display a command suggestion with risk indicators"""
        risk_colors = {
            RiskLevel.SAFE: "🟢",
            RiskLevel.MODERATE: "🟡", 
            RiskLevel.DANGEROUS: "🔴"
        }
        
        risk_icon = risk_colors[suggestion.risk_level]
        confidence_pct = int(suggestion.confidence * 100)
        
        print(f"\n{risk_icon} Suggestion {num} ({confidence_pct}% confidence):")
        print(f"   Command: {suggestion.command}")
        print(f"   Explanation: {suggestion.explanation}")
        
        if suggestion.warnings:
            print(f"   ⚠️  Warnings:")
            for warning in suggestion.warnings:
                print(f"      • {warning}")
    
    def _execute_command(self, suggestion: CommandSuggestion, original_input: str):
        """Execute a command with safety checks"""
        if suggestion.risk_level == RiskLevel.DANGEROUS:
            confirm = input(f"\n🔴 DANGEROUS COMMAND: {suggestion.command}\nType 'I UNDERSTAND' to proceed: ")
            if confirm != "I UNDERSTAND":
                print("Command cancelled for safety.")
                return
        
        if self.dry_run_mode:
            print(f"\n🔒 DRY RUN MODE - Would execute: {suggestion.command}")
            print("(Use 'toggle dry-run' to enable actual execution)")
            return
        
        print(f"\n⚡ Executing: {suggestion.command}")
        
        try:
            result = subprocess.run(
                suggestion.command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=30
            )
            
            print(f"Exit code: {result.returncode}")
            if result.stdout:
                print(f"Output:\n{result.stdout}")
            if result.stderr:
                print(f"Error:\n{result.stderr}")
            
            # Add to history
            self.history.add_entry(
                original_input,
                suggestion.command,
                result.returncode,
                result.stdout + result.stderr
            )
            
        except subprocess.TimeoutExpired:
            print("Command timed out after 30 seconds")
        except Exception as e:
            print(f"Execution error: {e}")

def main():
    """Main shell loop"""
    shell = AIShell()
    
    print("🤖 AI-Native Linux Shell (MVP) with Ollama Integration")
    print("Make sure Ollama is running: 'ollama serve'")
    print("Recommended model: 'ollama pull llama3.2'")
    print("Type commands in natural language, 'help' for examples, or 'quit' to exit")
    print("Currently in DRY-RUN mode - use 'toggle dry-run' to enable execution\n")
    
    # Check Ollama availability on startup
    ollama = OllamaClient()
    if ollama.is_available():
        print("✅ Ollama is running and ready!")
    else:
        print("⚠️  Ollama not detected - will use basic pattern matching")
        print("   To enable AI features: 'ollama serve' in another terminal")
    print()
    
    while True:
        try:
            user_input = input("ai-shell> ").strip()
            
            if user_input.lower() in ['quit', 'exit']:
                print("Goodbye! 👋")
                break
            
            if user_input.lower() == 'help':
                print("""
🤖 AI Shell Help:

Natural Language Examples (works much better with Ollama!):
  • "create a user named alice and give her sudo privileges"
  • "show me all files in the /var/log directory"
  • "install nginx web server"
  • "what processes are currently running?"
  • "restart the apache2 service" 
  • "make the script.sh file executable"
  • "check how much disk space is available"
  • "find files containing 'error' in /var/log"

Special Commands:
  • explain <command> - Explain what a command does
  • history <query> - Search command history
  • toggle dry-run - Enable/disable actual execution
  • help - Show this help
  • quit - Exit shell

💡 Tip: With Ollama running, you can use more natural language!
   Instead of "install package nginx" try "I need to set up a web server with nginx"
                """)
                continue
            
            if not user_input:
                continue
            
            shell.process_input(user_input)
            
        except KeyboardInterrupt:
            print("\nUse 'quit' to exit")
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    main()