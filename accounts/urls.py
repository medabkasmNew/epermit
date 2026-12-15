from django.urls import path

from . import views , authViews , tokensViews , profileViews

app_name = "accounts"

urlpatterns = [
    path("health/", views.HealthView.as_view(), name="health"),
    path("whoami/", views.WhoAmIView.as_view(), name="whoami"),

    path("refresh/", tokensViews.RefreshView.as_view(), name="refresh"),
    
    path("login/", authViews.LoginView.as_view(), name="login"),
    path("logout/", authViews.LogoutView.as_view(), name="logout"),
    path("change-password/", authViews.ChangePasswordView.as_view(), name="change-password"),
    
    path("profile/", profileViews.ProfileView.as_view(), name="profile"),
    
]

#curl -X POST http://127.0.0.1:8000/api/accounts/login/ -H "Content-Type: application/json" -d '{"badge_number":"2222","password":"mohamed2016#"}'