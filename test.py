import google.generativeai as genai

# Configure with your API key
API_KEY = "AIzaSyDsEGKy9a8W_l7BlozFFY96ByExXdaXtHg"  # Replace with your actual API key
genai.configure(api_key=API_KEY)

print("=" * 80)
print("AVAILABLE GEMINI MODELS")
print("=" * 80)

# List all available models
for model in genai.list_models():
    print(f"\nModel Name: {model.name}")
    print(f"Display Name: {model.display_name}")
    print(f"Description: {model.description}")
    print(f"Supported Methods: {model.supported_generation_methods}")
    print(f"Input Token Limit: {model.input_token_limit}")
    print(f"Output Token Limit: {model.output_token_limit}")
    print("-" * 80)

print("\n" + "=" * 80)
print("MODELS THAT SUPPORT 'generateContent'")
print("=" * 80)

# Filter models that support generateContent (what we need for resume analysis)
generate_content_models = [
    m for m in genai.list_models() 
    if 'generateContent' in m.supported_generation_methods
]

for model in generate_content_models:
    print(f"✓ {model.name}")

print("\n" + "=" * 80)
print("RECOMMENDED MODELS FOR YOUR APP")
print("=" * 80)
print("""
For Resume Analysis, use one of these:

1. gemini-1.5-flash (RECOMMENDED)
   - Fast and cost-effective
   - Good for production
   - Model name: 'gemini-1.5-flash'

2. gemini-1.5-pro
   - More powerful analysis
   - Better for complex tasks
   - Model name: 'gemini-1.5-pro'

3. gemini-2.0-flash-exp (EXPERIMENTAL)
   - Latest model
   - May have changes
   - Model name: 'gemini-2.0-flash-exp'

Usage in your code:
    self.model = genai.GenerativeModel('gemini-1.5-flash')
""")