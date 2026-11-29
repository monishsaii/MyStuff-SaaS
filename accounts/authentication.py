from rest_framework.authentication import TokenAuthentication


class BearerTokenAuthentication(TokenAuthentication):
    """Token auth that expects `Authorization: Bearer <token>`.

    Using the Bearer keyword lets Swagger UI's "Authorize" dialog accept the
    raw token without the user having to type a prefix.
    """

    keyword = "Bearer"
