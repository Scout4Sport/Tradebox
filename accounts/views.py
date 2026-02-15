from rest_framework import generics, permissions, status
from rest_framework.response import Response
from .serializers import RegisterSerializer


class RegisterView(generics.CreateAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = RegisterSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            {
                "detail": "Registration submitted. Await company owner approval.",
                "user_id": user.id,
                "email": user.email,
                "is_active": user.is_active,
            },
            status=status.HTTP_201_CREATED,
        )
