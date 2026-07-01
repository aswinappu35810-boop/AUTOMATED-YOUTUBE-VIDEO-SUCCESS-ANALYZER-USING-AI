"""
Google Cloud Setup Helper for YouTube Prediction
This script helps configure Google Cloud services for transcript processing
"""

import os
import sys
import json
from pathlib import Path


def print_header(text):
    """Print formatted header"""
    print("\n" + "="*70)
    print(f"  {text}")
    print("="*70 + "\n")


def check_environment():
    """Check if required packages are installed"""
    print_header("CHECKING INSTALLED PACKAGES")
    
    required_packages = {
        'google.cloud.speech': 'google-cloud-speech',
        'google.cloud.translate': 'google-cloud-translate',
        'google.generativeai': 'google-generativeai',
        'textblob': 'textblob',
    }
    
    missing = []
    for import_name, package_name in required_packages.items():
        try:
            __import__(import_name)
            print(f"✓ {package_name} is installed")
        except ImportError:
            print(f"✗ {package_name} is NOT installed")
            missing.append(package_name)
    
    if missing:
        print(f"\n⚠  Missing packages: {', '.join(missing)}")
        print(f"\nInstall them with:")
        print(f"  pip install {' '.join(missing)}")
        return False
    
    print("\n✓ All required packages are installed!")
    return True


def check_google_credentials():
    """Check if Google Cloud credentials are configured"""
    print_header("CHECKING GOOGLE CLOUD CREDENTIALS")
    
    creds_path = os.environ.get('GOOGLE_APPLICATION_CREDENTIALS')
    
    if creds_path:
        print(f"✓ GOOGLE_APPLICATION_CREDENTIALS is set")
        print(f"  Path: {creds_path}")
        
        if os.path.exists(creds_path):
            print(f"✓ Credentials file exists")
            try:
                with open(creds_path, 'r') as f:
                    creds = json.load(f)
                project_id = creds.get('project_id', 'Unknown')
                print(f"✓ Project ID: {project_id}")
                return True
            except Exception as e:
                print(f"✗ Error reading credentials: {e}")
                return False
        else:
            print(f"✗ Credentials file NOT found at {creds_path}")
            return False
    else:
        print(f"✗ GOOGLE_APPLICATION_CREDENTIALS is NOT set")
        return False


def check_gemini_api():
    """Check if Gemini API key is configured"""
    print_header("CHECKING GOOGLE GEMINI API")
    
    api_key = os.environ.get('GOOGLE_API_KEY')
    
    if api_key:
        print(f"✓ GOOGLE_API_KEY is set")
        print(f"  Key (masked): {api_key[:10]}...{api_key[-4:]}")
        return True
    else:
        print(f"✗ GOOGLE_API_KEY is NOT set")
        print(f"\nYou can set it with:")
        print(f"  Windows (cmd): set GOOGLE_API_KEY=your_key_here")
        print(f"  Windows (PowerShell): $env:GOOGLE_API_KEY = 'your_key_here'")
        print(f"  Linux/Mac: export GOOGLE_API_KEY=your_key_here")
        return False


def setup_instructions():
    """Print setup instructions"""
    print_header("SETUP INSTRUCTIONS")
    
    print("""
1. INSTALL REQUIRED PACKAGES
   pip install -r requirements.txt

2. SET UP GOOGLE CLOUD (for Speech & Translation)
   a) Create Google Cloud Project at https://console.cloud.google.com/
   b) Enable APIs:
      - Cloud Speech-to-Text API
      - Cloud Translation API
   c) Create Service Account and download JSON key
   d) Set environment variable:
      - Windows: set GOOGLE_APPLICATION_CREDENTIALS=path/to/key.json
      - Linux/Mac: export GOOGLE_APPLICATION_CREDENTIALS=path/to/key.json

3. SET UP GOOGLE GEMINI API (for content feedback)
   a) Go to https://makersuite.google.com/app/apikey
   b) Create API key
   c) Set environment variable:
      - Windows: set GOOGLE_API_KEY=your_api_key
      - Linux/Mac: export GOOGLE_API_KEY=your_api_key

4. VERIFY SETUP
   python setup_google_cloud.py --verify

5. START YOUR APPLICATION
   python manage.py runserver
""")


def verify_setup():
    """Verify all setup requirements"""
    print_header("VERIFYING SETUP")
    
    results = []
    
    # Check packages
    print("\n1. Checking packages...")
    packages_ok = check_environment()
    results.append(("Packages", packages_ok))
    
    # Check Google Cloud credentials
    print("\n2. Checking Google Cloud credentials...")
    creds_ok = check_google_credentials()
    results.append(("Google Cloud Credentials", creds_ok))
    
    # Check Gemini API
    print("\n3. Checking Gemini API...")
    gemini_ok = check_gemini_api()
    results.append(("Gemini API", gemini_ok))
    
    # Summary
    print_header("VERIFICATION SUMMARY")
    
    all_ok = True
    for name, ok in results:
        status = "✓" if ok else "✗"
        print(f"{status} {name}")
        if not ok:
            all_ok = False
    
    if all_ok:
        print("\n✓ All requirements met! Your setup is ready.")
        print("\nYou can now use the following APIs:")
        print("  - /api/transcript/ - Extract transcript from video")
        print("  - /api/transcript/process/ - Complete processing pipeline")
        print("  - /api/transcript/detect-language/ - Detect language")
        print("  - /api/transcript/translate/ - Translate to English")
        print("  - /api/transcript/analyze/ - Analyze content")
    else:
        print("\n⚠  Some requirements are missing.")
        print("See instructions above to complete setup.")
    
    return all_ok


def main():
    """Main function"""
    if len(sys.argv) > 1:
        if sys.argv[1] == '--verify':
            verify_setup()
            return
        elif sys.argv[1] == '--setup':
            setup_instructions()
            return
        elif sys.argv[1] == '--help':
            print("""
Google Cloud Setup Helper

Usage:
  python setup_google_cloud.py [option]

Options:
  --verify    Verify current setup configuration
  --setup     Show setup instructions
  --help      Show this help message
  (no args)   Run complete setup check and instructions
""")
            return
    
    # Default: show everything
    print("""
╔════════════════════════════════════════════════════════════════════╗
║     YOUTUBE PREDICTION - GOOGLE CLOUD SETUP HELPER                 ║
║     Configure transcript processing capabilities                   ║
╚════════════════════════════════════════════════════════════════════╝
""")
    
    check_environment()
    check_google_credentials()
    check_gemini_api()
    setup_instructions()
    
    # Ask if user wants to verify
    print("\nWould you like to verify your setup now? (y/n): ", end="")
    response = input().strip().lower()
    if response == 'y':
        verify_setup()


if __name__ == '__main__':
    main()
