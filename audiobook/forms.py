from django import forms
from .models import AudioBook

class AudioBookForm(forms.ModelForm):
    text_file = forms.FileField(required=False, label="Upload .txt File", widget=forms.FileInput(attrs={'class': 'form-control'}))
    
    input_text = forms.CharField(
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 5, 'placeholder': 'Type or paste your text here...'}),
        required=False,
        label="Manual Text Content"
    )
    
    class Meta:
        model = AudioBook
        fields = ['title', 'input_text']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Enter title for your audiobook'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        input_text = cleaned_data.get('input_text')
        text_file = cleaned_data.get('text_file')

        if not input_text and not text_file:
            raise forms.ValidationError("Please provide either text or a file.")
        
        if text_file:
            if not text_file.name.lower().endswith(('.txt', '.pdf', '.docx')):
                raise forms.ValidationError("Only .txt, .pdf, and .docx files are allowed.")
        
        return cleaned_data
