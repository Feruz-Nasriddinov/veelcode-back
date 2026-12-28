from pathlib import PurePosixPath

from django.conf import settings
from django.contrib.auth import get_user_model
from rest_framework import serializers
from rest_framework.settings import api_settings

from .models import Comment, PullRequest, Ticket, TicketFile, UpdateTicket


class PRAnswerSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    is_mergeable = serializers.BooleanField()

class CommentAuthorSerializer(serializers.ModelSerializer):
    class Meta:
        model = get_user_model()
        fields = ['id', 'username']

class ReadCommentSerializer(serializers.ModelSerializer):
    user = CommentAuthorSerializer(read_only = True)
    liked_by_me = serializers.BooleanField(read_only = True, default = False)

    class Meta:
        model = Comment
        fields = ['id', 'text', 'like_count', 'liked_by_me', 'created_at', 'user']

class WriteAndPatchCommentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Comment
        fields = ['id', 'text']
        read_only_fields = ['id']

class TicketFileSerializer(serializers.ModelSerializer):
    pull_request_id = serializers.CharField(read_only=True)

    class Meta:
        model = TicketFile
        fields = ['id', 'pull_request_id', 'directory', 'content', 'is_new', 'is_modified']
        read_only_fields = ['id']

class PRSerializer(serializers.ModelSerializer):
    pr_files = TicketFileSerializer(many=True, read_only=True)

    class Meta:
        model = PullRequest
        fields = ['id', 'title', 'description', 'pr_files']

class PRUploadSerializer(serializers.ModelSerializer):
    pr_files = TicketFileSerializer(many=True)
    
    class Meta:
        model = PullRequest
        fields = ['id', 'title', 'description', 'is_mergeable', 'pr_files']

class TicketFileUploadSerializer(TicketFileSerializer):
    class Meta(TicketFileSerializer.Meta):
        fields = ['id', 'directory', 'is_hidden']

class TicketFileEntrySerializer(serializers.Serializer):
    content = serializers.CharField(trim_whitespace=False, allow_blank=True)
    is_hidden = serializers.BooleanField(default=False)

    def validate_content(self, value):
        return validate_ticket_content(value)

class TicketFilesUploadSerializer(serializers.Serializer):
    def to_internal_value(self, data):
        if not isinstance(data, dict):
            raise serializers.ValidationError(
                {api_settings.NON_FIELD_ERRORS_KEY: [
                    'Expected an object mapping file paths to files.'
                ]}
            )
        if not data:
            raise serializers.ValidationError(
                {api_settings.NON_FIELD_ERRORS_KEY: ['At least one file is required.']}
            )
        if len(data) > settings.TICKET_MAX_FILES:
            raise serializers.ValidationError(
                {api_settings.NON_FIELD_ERRORS_KEY: [
                    f'A ticket can have at most {settings.TICKET_MAX_FILES} files.'
                ]}
            )

        errors = {}
        cleaned = {}

        for path, entry in data.items():
            path_error = validate_submission_path(path)
            if path_error:
                errors[printable(path)] = [path_error]
                continue
            file = TicketFileEntrySerializer(data=entry)
            if not file.is_valid():
                errors[printable(path)] = file.errors
                continue
            normalized = str(PurePosixPath(path))
            if normalized in cleaned:
                errors[printable(path)] = ['This path is listed more than once.']
                continue
            cleaned[normalized] = file.validated_data

        if errors:
            raise serializers.ValidationError(errors)

        return cleaned

class TicketWithFilesAndPullRequestsSerializer(serializers.ModelSerializer):
    files = TicketFileSerializer(many=True, read_only=True)
    pull_requests = PRSerializer(many=True, read_only = True)
    comment_count = serializers.IntegerField(read_only = True)

    class Meta:
        model = Ticket
        fields = ['id', 'title', 'description', 'is_code_review', 'pull_requests', 'files', 'difficulty', 'field', 'language', 'framework', 'comment_count', 'source']

class TicketSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ticket
        fields = ['id', 'title', 'description', 'difficulty', 'field', 'language', 'is_code_review', 'framework', 'source']#time_required is not included because uploaded tickets should be checked and run by admins and recorded
        read_only_fields = ['id']

class UpdateTicketSerializer(serializers.ModelSerializer):
    class Meta:
        model = UpdateTicket
        fields = ['id', 'title', 'new_content', 'created_at']
        read_only_fields = ['id']

    def validate_new_content(self, value):
        return validate_ticket_content(value)

class UpdateTicketReadSerializer(serializers.ModelSerializer):
    ticket = TicketSerializer(read_only = True)
    ticket_file = TicketFileSerializer(read_only = True)

    class Meta:
        model = UpdateTicket
        fields = ['id', 'title', 'ticket', 'ticket_file', 'status', 'created_at']

class SubmissionFilesSerializer(serializers.Serializer):
    def to_internal_value(self, data):
        if not isinstance(data, dict):
            raise serializers.ValidationError(
                {api_settings.NON_FIELD_ERRORS_KEY: [
                    'Expected an object mapping file paths to file contents.'
                ]}
            )
        if not data:
            raise serializers.ValidationError(
                {api_settings.NON_FIELD_ERRORS_KEY: ['At least one file is required.']}
            )
        if len(data) > settings.SUBMISSION_MAX_FILES:
            raise serializers.ValidationError(
                {api_settings.NON_FIELD_ERRORS_KEY: [
                    f'At most {settings.SUBMISSION_MAX_FILES} files are allowed.'
                ]}
            )

        errors = {}
        cleaned = {}
        total_bytes = 0

        for path, content in data.items():
            path_error = validate_submission_path(path)
            if path_error:
                errors[printable(path)] = [path_error]
                continue
            if not isinstance(content, str):
                errors[printable(path)] = ['File content must be a string.']
                continue
            try:
                total_bytes += len(content.encode('utf-8'))
            except UnicodeEncodeError:
                errors[printable(path)] = ['File content must be valid text.']
                continue
            cleaned[str(PurePosixPath(path))] = content

        for path in path_collisions(cleaned.keys()):
            errors[printable(path)] = ['A file and a folder cannot share the same path.']

        if errors:
            raise serializers.ValidationError(errors)

        if total_bytes > settings.SUBMISSION_MAX_TOTAL_BYTES:
            raise serializers.ValidationError(
                {api_settings.NON_FIELD_ERRORS_KEY: [
                    f'Submission is larger than the {settings.SUBMISSION_MAX_TOTAL_BYTES} byte limit.'
                ]}
            )

        return cleaned


def printable(path):
    return str(path).encode('utf-8', 'replace').decode('utf-8')


def path_collisions(paths):
    clashing = set()
    for path in paths:
        for parent in PurePosixPath(path).parents:
            if str(parent) in paths:
                clashing.update({path, str(parent)})
    return clashing


def validate_submission_path(path):
    if not isinstance(path, str) or not path.strip():
        return 'File path must be a non-empty string.'
    if len(path) > settings.SUBMISSION_MAX_PATH_LENGTH:
        return f'File path is longer than {settings.SUBMISSION_MAX_PATH_LENGTH} characters.'
    if '\x00' in path:
        return 'File path may not contain null bytes.'
    if '\\' in path:
        return 'Use "/" as the path separator.'
    if path.startswith('/'):
        return 'File path must be relative.'
    try:
        path.encode('utf-8')
    except UnicodeEncodeError:
        return 'File path must be valid text.'
    parts = PurePosixPath(path).parts
    if not parts:
        return 'File path must name a file.'
    if '..' in parts:
        return 'File path may not contain "..".'
    if any(':' in part for part in parts):
        return 'File path may not contain ":".'
    return None


def validate_ticket_content(value):
    if len(value) > settings.TICKET_FILE_MAX_CHARS:
        raise serializers.ValidationError(
            f'File is longer than {settings.TICKET_FILE_MAX_CHARS} characters.'
        )
    try:
        value.encode('utf-8')
    except UnicodeEncodeError:
        raise serializers.ValidationError('File content must be valid text.')
    return value
