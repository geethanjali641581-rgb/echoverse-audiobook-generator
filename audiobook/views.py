import os
import uuid
from django.shortcuts import render, redirect, get_object_or_404
from django.views import View
from django.views.generic import TemplateView, CreateView, ListView, DetailView, FormView
from django.contrib.auth import login, logout, authenticate
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.urls import reverse_lazy
from django.http import HttpResponse, Http404
from django.conf import settings
from gtts import gTTS
import pdfplumber
import docx
from .models import AudioBook, UserProfile
from .forms import AudioBookForm

def extract_text_from_file(file):
    """Extracts text based on file format (.txt, .pdf, .docx) with robust encoding detection."""
    filename = file.name.lower()
    
    # Reset file pointer to beginning
    file.seek(0)
    
    if filename.endswith('.txt'):
        content = file.read()
        # Try common encodings
        for encoding in ['utf-8', 'latin-1', 'cp1252']:
            try:
                return content.decode(encoding)
            except UnicodeDecodeError:
                continue
        return content.decode('utf-8', errors='ignore')
    
    elif filename.endswith('.pdf'):
        text = []
        try:
            with pdfplumber.open(file) as pdf:
                for page in pdf.pages:
                    extracted = page.extract_text()
                    if extracted:
                        text.append(extracted)
            return "\n".join(text)
        except Exception as e:
            print(f"PDF Extraction Error: {e}")
            raise ValueError(f"Failed to extract text from PDF: {str(e)}")
    
    elif filename.endswith('.docx'):
        try:
            doc = docx.Document(file)
            return "\n".join([para.text for para in doc.paragraphs])
        except Exception as e:
            print(f"Docx Extraction Error: {e}")
            raise ValueError(f"Failed to extract text from Word document: {str(e)}")
    
    return ""

class HomeView(TemplateView):
    template_name = 'audiobook/home.html'

class SignUpView(CreateView):
    form_class = UserCreationForm
    template_name = 'audiobook/registration/signup.html'
    success_url = reverse_lazy('login')

    def get(self, request, *args, **kwargs):
        messages.info(request, "Join our community today! Start converting your documents into natural AI speech.")
        return super().get(request, *args, **kwargs)

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Account created successfully! Welcome to EchoVerse.")
        return response

class LoginView(FormView):
    form_class = AuthenticationForm
    template_name = 'audiobook/registration/login.html'
    success_url = reverse_lazy('dashboard')

    def get(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.info(request, "Welcome back! Please sign in to access your library and conversion credits.")
        return super().get(request, *args, **kwargs)

    def form_valid(self, form):
        login(self.request, form.get_user())
        messages.info(self.request, f"Welcome back, {form.get_user().username}!")
        return super().form_valid(form)

def logout_view(request):
    logout(request)
    return redirect('home')

class DashboardView(LoginRequiredMixin, ListView):
    model = AudioBook
    template_name = 'audiobook/dashboard.html'
    context_object_name = 'audiobooks'

    def get(self, request, *args, **kwargs):
        # Ensure profile exists (safety for existing users)
        profile, created = UserProfile.objects.get_or_create(user=request.user)
        
        # Reset limit if it's a new day
        profile.reset_daily_limit_if_new_day()
        
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        return AudioBook.objects.filter(user=self.request.user)

class ConvertView(LoginRequiredMixin, FormView):
    template_name = 'audiobook/convert.html'
    form_class = AudioBookForm
    success_url = reverse_lazy('dashboard')

    def form_valid(self, form):
        user_profile = self.request.user.profile
        user_profile.reset_daily_limit_if_new_day()
        
        # Check limits for FREE users
        LIMIT = 3
        if user_profile.subscription_tier == 'free' and user_profile.conversions_today >= LIMIT:
            messages.error(self.request, f"You have reached your daily limit of {LIMIT} conversions. Upgrade to Pro for unlimited access!")
            return redirect('pricing')

        audiobook = form.save(commit=False)
        audiobook.user = self.request.user
        
        # Handle file upload if provided
        text_file = form.cleaned_data.get('text_file')
        if text_file:
            try:
                extracted_text = extract_text_from_file(text_file)
                if extracted_text.strip():
                    audiobook.input_text = extracted_text
                else:
                    form.add_error('text_file', "Could not extract text from the file. It might be empty or protected.")
                    return self.form_invalid(form)
            except Exception as e:
                form.add_error('text_file', f"Error processing file: {str(e)}")
                return self.form_invalid(form)
        
        # Character limit for FREE users
        CHAR_LIMIT = 5000
        if user_profile.subscription_tier == 'free' and len(audiobook.input_text) > CHAR_LIMIT:
            form.add_error(None, f"Free tier is limited to {CHAR_LIMIT} characters per conversion. Please shorten your text or upgrade to Pro.")
            return self.form_invalid(form)
        
        # Generate Audio using gTTS
        try:
            tts = gTTS(text=audiobook.input_text, lang='en')
            filename = f"audio_{uuid.uuid4().hex}.mp3"
            
            # Ensure media/audiobooks directory exists
            audio_dir = os.path.join(settings.MEDIA_ROOT, 'audiobooks')
            if not os.path.exists(audio_dir):
                os.makedirs(audio_dir)
            
            audio_path = os.path.join(audio_dir, filename)
            tts.save(audio_path)
            
            audiobook.audio_file = os.path.join('audiobooks', filename)
            audiobook.save()
            
            # Update user stats
            user_profile.conversions_today += 1
            user_profile.save()
            
            messages.success(self.request, "Audiobook generated successfully!")
            return redirect('audiobook_detail', pk=audiobook.pk)
        except Exception as e:
            form.add_error(None, f"Error generating audio: {str(e)}")
            return self.form_invalid(form)

class AudioBookDetailView(LoginRequiredMixin, DetailView):
    model = AudioBook
    template_name = 'audiobook/audiobook_detail.html'
    context_object_name = 'audiobook'

    def get_queryset(self):
        return AudioBook.objects.filter(user=self.request.user)

def download_audio(request, pk):
    audiobook = get_object_or_404(AudioBook, pk=pk)
    # Allow download if user owns it OR if it is public
    if audiobook.user != request.user and not audiobook.is_public:
        raise Http404
    
    file_path = audiobook.audio_file.path
    if os.path.exists(file_path):
        with open(file_path, 'rb') as fh:
            response = HttpResponse(fh.read(), content_type="audio/mpeg")
            response['Content-Disposition'] = 'attachment; filename=' + os.path.basename(file_path)
            return response
    raise Http404

class PricingView(TemplateView):
    template_name = 'audiobook/pricing.html'

class PublicAudioBookView(DetailView):
    model = AudioBook
    template_name = 'audiobook/public_detail.html'
    context_object_name = 'audiobook'
    slug_url_kwarg = 'slug'
    slug_field = 'share_slug'

    def get_queryset(self):
        return AudioBook.objects.filter(is_public=True)

class ToggleShareView(LoginRequiredMixin, View):
    def post(self, request, pk):
        audiobook = get_object_or_404(AudioBook, pk=pk, user=request.user)
        audiobook.is_public = not audiobook.is_public
        audiobook.save()
        status = "public" if audiobook.is_public else "private"
        messages.success(request, f"Audiobook is now {status}!")
        return redirect('dashboard')

class UpgradeToProView(LoginRequiredMixin, View):
    def post(self, request):
        profile = request.user.profile
        profile.subscription_tier = 'pro'
        profile.save()
        messages.success(request, "Congratulations! You are now a PRO user with unlimited generations.")
        return redirect('dashboard')
