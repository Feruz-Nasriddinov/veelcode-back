from rest_framework.pagination import PageNumberPagination


class ProblemPagination(PageNumberPagination):
    max_page_size = 250
    page_size = 100

class CommentPagination(PageNumberPagination):
    max_page_size = 150
    page_size = 50

class HistoryPagination(PageNumberPagination):
    max_page_size = 100
    page_size = 20