from uuid import uuid4

from django.conf import settings
from django.db import models
from django.utils import timezone


class Problem(models.Model):
    DIFFICULTY_CHOICES = [
        ('easy', 'easy'),
        ('medium', 'medium'),
        ('hard', 'hard')
    ]

    STATUS_CHOICES = [
        ('pending', 'pending'),
        ('accepted', 'accepted'),
        ('rejected', 'rejected')
    ]

    FIELD_CHOICES = [
        ('backend', 'backend'),
        ('frontend', 'frontend'),
        ('devops', 'devops')
    ]

    LANGUAGE_CHOICES = [
        ('python', 'python'),
        ('javascript', 'javascript'),
        ('typescript', 'typescript'),
        ('golang', 'golang'),
        ('java', 'java'),
    ]

    FRAMEWORK_CHOICES = [
        ('django', 'django'),
        ('django rest framework', 'django rest framework'),
        ('react', 'react'),
        ('next.js', 'next.js'),
        ('spring boot', 'spring boot'),
    ]
    
    id = models.UUIDField(
        primary_key=True,
        default=uuid4,
        editable=False
    )
    title = models.CharField(max_length=300)
    description = models.CharField(max_length=500)
    difficulty = models.CharField(choices=DIFFICULTY_CHOICES, max_length=6)
    time_required = models.IntegerField(default=0)
    '''this field is not how much time the user is expected to solve the problem ->
    it is how much time is required for the problem to finish being tested in a container'''
    status = models.CharField(choices=STATUS_CHOICES, max_length=8, default='pending')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    '''when building the auth, deletion of accounts ->
    should be impossible and only the name and the email should be removed ->                                                                
    while this field points to something real'''
    created_at = models.DateTimeField(auto_now_add=True)
    field = models.CharField(choices=FIELD_CHOICES, max_length=8)
    language = models.CharField(choices=LANGUAGE_CHOICES, max_length=10)
    framework = models.CharField(choices=FRAMEWORK_CHOICES, max_length=50)
    submission_count = models.PositiveIntegerField(default=0)
    source = models.CharField(max_length=255, blank=True, null=True)#mostly open source github repos/links
    version = models.PositiveIntegerField(default=1)
    rejected_at = models.DateTimeField(null=True, blank=True)
    is_code_review = models.BooleanField(default=False)
    #TODO: add dummy code review tasks to seed.py and seed the db
    def save(self, *args, **kwargs):
        if self.status != 'rejected':
            self.rejected_at = None
        elif self.rejected_at is None:
            self.rejected_at = timezone.now()
        update_fields = kwargs.get('update_fields')
        if update_fields is not None and 'status' in update_fields:
            kwargs['update_fields'] = {*update_fields, 'rejected_at'}
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.title}-{self.difficulty}"

class PullRequest(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid4,
        editable=False
    )
    pr_set = models.ForeignKey(Problem, on_delete=models.CASCADE, related_name='pull_requests')
    title = models.CharField(max_length=255)
    description = models.TextField()#NOTE: description for prs is the comment given by the author of the pr meaning sometimes these can be empty too (from real life experience...)
    is_mergeable = models.BooleanField(default=False)

class ProblemFile(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid4,
        editable=False
    )
    problem = models.ForeignKey(
        Problem,
        on_delete=models.CASCADE,
        related_name='files'
    )
    pull_request = models.ForeignKey(
        PullRequest,
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='pr_files'
    )
    directory = models.CharField(max_length=255)
    content = models.TextField()
    is_new = models.BooleanField(default=False, blank=True, null=True)
    is_modified = models.BooleanField(default=False, blank=True, null=True)#NOTE: this field is for identifyng which files have been changed, the reason there can be False too is some other unchanged files could be useful too while analyzing the changes
    is_hidden = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields = ['problem', 'directory'],
                name = 'unique_problem_file_path'
            )
        ]

    def __str__(self):
        return f'{self.problem.title}-{self.directory}'

class UpdateProblem(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid4,
        editable=False
    )
    STATUS_CHOICES = [
            ('pending', 'pending'),
            ('accepted', 'accepted'),
            ('rejected', 'rejected')
        ]

    title = models.CharField(max_length=255)
    problem = models.ForeignKey(Problem, on_delete=models.CASCADE)
    problem_file = models.ForeignKey(ProblemFile, on_delete=models.CASCADE)
    new_content = models.TextField()
    status = models.CharField(choices=STATUS_CHOICES, max_length=8, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.problem.id}-{self.problem_file.directory}'

class Comment(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid4,
        editable=False
    )
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    problem = models.ForeignKey(Problem, on_delete=models.CASCADE, related_name='comments')
    text = models.CharField(max_length=1000)
    like_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']
        indexes = [
            models.Index(fields=['problem', '-created_at'])
        ]

    def __str__(self):
        return f"{self.user.username if self.user else '[deleted]'}-{self.text}"

class Like(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    comment = models.ForeignKey(Comment, on_delete=models.CASCADE, related_name='likes')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields= ['user', 'comment'],
                name = 'unique_user_comment_like'
            )
        ]

    def __str__(self):
        return f"{self.user.username if self.user else '[deleted]'}-{self.created_at}"