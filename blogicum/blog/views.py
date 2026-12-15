from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.timezone import now
from django.views.decorators.http import require_POST

from core.constants import POSTS_BY_PAGE

from .forms import CommentForm, PostForm, ProfileForm
from .models import Category, Comment, Post


def published_posts():
    return Q(
        is_published=True,
        pub_date__lte=now(),
        category__is_published=True,
    )


def select_posts(posts):
    return posts.select_related('author', 'category', 'location').annotate(
        comment_count=Count('comments'),
    ).order_by('-pub_date', '-pk')


def get_post_for_user(post_id, user):
    visible = published_posts()
    if user.is_authenticated:
        visible |= Q(author=user)
    return get_object_or_404(
        Post.objects.select_related('author', 'category', 'location'),
        visible,
        pk=post_id,
    )


def get_post_page(request, posts):
    return Paginator(select_posts(posts), POSTS_BY_PAGE).get_page(
        request.GET.get('page')
    )


def index(request):
    posts = Post.objects.filter(published_posts())
    return render(request, 'blog/index.html', {
        'page_obj': get_post_page(request, posts),
    })


def category_posts(request, category_slug):
    category = get_object_or_404(
        Category, slug=category_slug, is_published=True
    )
    posts = category.posts.filter(published_posts())
    return render(request, 'blog/category.html', {
        'category': category,
        'page_obj': get_post_page(request, posts),
    })


def profile(request, username):
    user = get_object_or_404(get_user_model(), username=username)
    posts = user.posts.all()
    # В чужом профиле показываю только доступные всем публикации.
    if user != request.user:
        posts = posts.filter(published_posts())
    return render(request, 'blog/profile.html', {
        'profile': user,
        'page_obj': get_post_page(request, posts),
    })


@login_required
def edit_profile(request):
    data = request.POST if request.method == 'POST' else None
    form = ProfileForm(data, instance=request.user)
    if form.is_valid():
        user = form.save()
        return redirect('blog:profile', username=user.username)
    return render(request, 'blog/user.html', {'form': form})


def render_post(request, post, form):
    return render(request, 'blog/detail.html', {
        'post': post,
        'form': form,
        'comments': post.comments.select_related('author'),
    })


def post_detail(request, post_id):
    post = get_post_for_user(post_id, request.user)
    return render_post(request, post, CommentForm())


@login_required
def create_post(request):
    data = request.POST if request.method == 'POST' else None
    files = request.FILES if request.method == 'POST' else None
    form = PostForm(data, files)
    if form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        post.save()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def edit_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if post.author_id != request.user.pk:
        return redirect('blog:post_detail', post_id=post_id)
    data = request.POST if request.method == 'POST' else None
    files = request.FILES if request.method == 'POST' else None
    form = PostForm(data, files, instance=post)
    if form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def delete_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if post.author_id != request.user.pk:
        return redirect('blog:post_detail', post_id=post_id)
    if request.method == 'POST':
        post.delete()
        return redirect('blog:index')
    return render(request, 'blog/create.html', {
        'form': PostForm(instance=post),
    })


@login_required
@require_POST
def add_comment(request, post_id):
    post = get_post_for_user(post_id, request.user)
    form = CommentForm(request.POST)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.post = post
        comment.author = request.user
        comment.save()
        return redirect('blog:post_detail', post_id=post_id)
    return render_post(request, post, form)


@login_required
def edit_comment(request, post_id, comment_id):
    comment = get_object_or_404(Comment, pk=comment_id, post_id=post_id)
    if comment.author_id != request.user.pk:
        return redirect('blog:post_detail', post_id=post_id)
    data = request.POST if request.method == 'POST' else None
    form = CommentForm(data, instance=comment)
    if form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/comment.html', {
        'comment': comment,
        'form': form,
    })


@login_required
def delete_comment(request, post_id, comment_id):
    comment = get_object_or_404(Comment, pk=comment_id, post_id=post_id)
    if comment.author_id != request.user.pk:
        return redirect('blog:post_detail', post_id=post_id)
    if request.method == 'POST':
        comment.delete()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/comment.html', {'comment': comment})
