export interface BlogStats {
  total_posts: number;
  published_posts: number;
  draft_posts: number;
  categories: number;
  tags: number;
  pending_comments: number;
  total_views: number;
}

export interface BlogCategory {
  id: string;
  name: string;
  slug: string;
  description?: string | null;
  parent_id?: string | null;
  sort_order: number;
  is_active: boolean;
  published_posts_count?: number;
}

export interface BlogTag {
  id: string;
  name: string;
  slug: string;
  color?: string | null;
  published_posts_count?: number;
}

export interface BlogPost {
  id: string;
  title: string;
  slug: string;
  excerpt?: string | null;
  content_html?: string;
  status: 'draft' | 'scheduled' | 'published' | 'archived';
  published_at?: string | null;
  is_featured: boolean;
  allow_comments: boolean;
  reading_time_min: number;
  view_count: number;
  category_id?: string | null;
  category?: BlogCategory | null;
  tags?: BlogTag[];
  tag_ids?: string[];
  author_name?: string | null;
  cover_url?: string | null;
  seo_title?: string | null;
  seo_description?: string | null;
  seo_keywords?: string | null;
  og_image_url?: string | null;
  locale: string;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface BlogComment {
  id: string;
  post_id: string;
  post_title?: string | null;
  post_slug?: string | null;
  author_name: string;
  author_email?: string | null;
  content: string;
  status: 'pending' | 'approved' | 'rejected' | 'spam';
  created_at?: string | null;
}
