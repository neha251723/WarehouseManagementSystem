from django.urls import path
from . import views as v
urlpatterns = [
    path("auth/login", v.Login.as_view()), path("auth/logout", v.Logout.as_view()), path("auth/me", v.Me.as_view()),
    path("warehouse", v.WarehouseView.as_view()),
    path("pallets/load", v.LoadView.as_view()),
    path("locations/<str:code>/unload", v.UnloadView.as_view()),
    path("shuttle", v.ShuttleView.as_view()),
    path("dashboard", v.DashboardView.as_view()),
    path("users", v.UserList.as_view()), path("users/<int:pk>", v.UserDetail.as_view()),
]
