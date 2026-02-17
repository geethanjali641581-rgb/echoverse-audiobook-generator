from django.urls import path
from . import views

urlpatterns = [
    path('', views.HomeView.as_view(), name='home'),
    path('signup/', views.SignUpView.as_view(), name='signup'),
    path('login/', views.LoginView.as_view(), name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('dashboard/', views.DashboardView.as_view(), name='dashboard'),
    path('convert/', views.ConvertView.as_view(), name='convert'),
    path('audiobook/<int:pk>/', views.AudioBookDetailView.as_view(), name='audiobook_detail'),
    path('audiobook/<int:pk>/download/', views.download_audio, name='download_audio'),
    path('pricing/', views.PricingView.as_view(), name='pricing'),
    path('shared/<slug:slug>/', views.PublicAudioBookView.as_view(), name='public_audiobook'),
    path('audiobook/<int:pk>/toggle-share/', views.ToggleShareView.as_view(), name='toggle_share'),
    path('upgrade-pro/', views.UpgradeToProView.as_view(), name='upgrade_pro'),
]
