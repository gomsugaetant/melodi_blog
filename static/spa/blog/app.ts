// @ts-nocheck
import { createApp, nextTick } from '/static/base/melodiJS/index.js';
import { store } from './store.js';
import { router } from './router.js';

const QUILL_TOOLBAR = [
  [{ header: [1, 2, 3, false] }],
  ['bold', 'italic', 'underline', 'strike'],
  [{ list: 'ordered' }, { list: 'bullet' }],
  ['blockquote', 'code-block'],
  ['link', 'image'],
  ['clean'],
];

function loadLabels(): Record<string, string> {
  const el = document.getElementById('melodi-blog-i18n');
  if (!el) return {};
  try {
    return JSON.parse(el.textContent || '{}');
  } catch (_err) {
    return {};
  }
}

function iconUrl(name: string, fill?: string): string {
  const fn = (window as any)._url;
  if (typeof fn === 'function') return fn('icons', fill ? { name, fill } : { name });
  const q = new URLSearchParams({ name });
  if (fill) q.set('fill', fill);
  return `/static_base_icons?${q.toString()}`;
}

function emptyPostForm() {
  return {
    id: null as string | null,
    title: '',
    slug: '',
    excerpt: '',
    content_html: '',
    status: 'draft',
    category_id: '',
    tag_ids: [] as string[],
    locale: 'fr',
    cover_url: '',
    is_featured: false,
    allow_comments: true,
    seo_title: '',
    seo_description: '',
    seo_keywords: '',
    og_image_url: '',
  };
}

function mountBlogSpa() {
  const host = document.getElementById('melodi-blog-app');
  if (!host) return;

  const labels = loadLabels();
  let searchTimer: any = null;
  let quillInstance: any = null;

  const app = createApp({
    store,
    router,
    data() {
      return {
        labels,
        postForm: emptyPostForm(),
        catForm: { id: null as string | null, name: '', slug: '', description: '', sort_order: 0, is_active: true },
        tagForm: { id: null as string | null, name: '', slug: '', color: '#4f46e5' },
        categoriesPage: 1,
        categoriesPerPage: 20,
        tagsPage: 1,
        tagsPerPage: 20,
      };
    },
    computed: {
      pagedCategories() {
        const list = this.$store.state.categories || [];
        return (window as any).melodi?.pagination?.slice(list, this.categoriesPage, this.categoriesPerPage)
          ?? list.slice((this.categoriesPage - 1) * this.categoriesPerPage, this.categoriesPage * this.categoriesPerPage);
      },
      pagedTags() {
        const list = this.$store.state.tags || [];
        return (window as any).melodi?.pagination?.slice(list, this.tagsPage, this.tagsPerPage)
          ?? list.slice((this.tagsPage - 1) * this.tagsPerPage, this.tagsPage * this.tagsPerPage);
      },
    },
    template: `
      <div>
        <!-- En-tête Mobile-First -->
        <div class="d-flex flex-column flex-md-row justify-content-between align-items-stretch align-items-md-center gap-3 mb-3">
          <div>
            <h1 class="h4 fw-bold mb-1">[[ labels.title ]]</h1>
            <p class="text-muted small mb-0">[[ labels.subtitle ]]</p>
          </div>
          <div class="d-flex flex-column flex-sm-row gap-2">
            <button type="button" class="ds-btn ds-btn-secondary ds-btn-sm" :disabled="$store.state.loading" @click="$store.dispatch('fetchAll')">
              <img :src="icon('refresh')" alt="" width="16" height="16">
              <span>[[ labels.refresh ]]</span>
            </button>
            <button type="button" class="ds-btn ds-btn-primary ds-btn-sm" @click="openNewPost">
              <img :src="icon('add', 'white')" alt="" width="16" height="16">
              <span>[[ labels.newPost ]]</span>
            </button>
          </div>
        </div>

        <div v-if="$store.state.error" class="ds-alert ds-alert-danger mb-3 d-flex justify-content-between align-items-center">
          <span>[[ $store.state.error ]]</span>
          <button type="button" class="ds-close-btn" @click="$store.commit('SET_ERROR', null)">✕</button>
        </div>

        <!-- KPIs -->
        <div class="row g-2 g-md-3 mb-3">
          <div class="col-6 col-md-3">
            <div class="bl-kpi-card">
              <div class="bl-kpi-icon"><img :src="icon('article', '#4f46e5')" alt="" width="20" height="20"></div>
              <div>
                <div class="bl-kpi-value">[[ $store.state.stats.total_posts ]]</div>
                <div class="bl-kpi-label">[[ labels.kpiTotal ]]</div>
              </div>
            </div>
          </div>
          <div class="col-6 col-md-3">
            <div class="bl-kpi-card">
              <div class="bl-kpi-icon"><img :src="icon('check_circle', '#10b981')" alt="" width="20" height="20"></div>
              <div>
                <div class="bl-kpi-value">[[ $store.state.stats.published_posts ]]</div>
                <div class="bl-kpi-label">[[ labels.kpiPublished ]]</div>
              </div>
            </div>
          </div>
          <div class="col-6 col-md-3">
            <div class="bl-kpi-card">
              <div class="bl-kpi-icon"><img :src="icon('edit_note', '#f59e0b')" alt="" width="20" height="20"></div>
              <div>
                <div class="bl-kpi-value">[[ $store.state.stats.draft_posts ]]</div>
                <div class="bl-kpi-label">[[ labels.kpiDrafts ]]</div>
              </div>
            </div>
          </div>
          <div class="col-6 col-md-3">
            <div class="bl-kpi-card">
              <div class="bl-kpi-icon"><img :src="icon('forum', '#ef4444')" alt="" width="20" height="20"></div>
              <div>
                <div class="bl-kpi-value">[[ $store.state.stats.pending_comments ]]</div>
                <div class="bl-kpi-label">[[ labels.kpiPendingComments ]]</div>
              </div>
            </div>
          </div>
        </div>

        <!-- Navigation interne SPA -->
        <div class="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-3">
          <div class="bl-tabs">
            <button type="button" class="bl-tab" :class="{ active: $store.state.activeTab === 'posts' }" @click="goTab('posts')">[[ labels.tabPosts ]]</button>
            <button type="button" class="bl-tab" :class="{ active: $store.state.activeTab === 'editor' }" @click="goTab('editor')">[[ labels.tabEditor ]]</button>
            <button type="button" class="bl-tab" :class="{ active: $store.state.activeTab === 'categories' }" @click="goTab('categories')">[[ labels.tabCategories ]]</button>
            <button type="button" class="bl-tab" :class="{ active: $store.state.activeTab === 'tags' }" @click="goTab('tags')">[[ labels.tabTags ]]</button>
            <button type="button" class="bl-tab" :class="{ active: $store.state.activeTab === 'comments' }" @click="goTab('comments')">
              [[ labels.tabComments ]]
              <span v-if="$store.state.stats.pending_comments > 0" class="ds-badge ds-badge-warning ms-1">[[ $store.state.stats.pending_comments ]]</span>
            </button>
          </div>
          <span class="small text-muted d-none d-lg-inline">[[ labels.headlessHint ]]</span>
        </div>

        <!-- VUE 1 : LISTE DES ARTICLES -->
        <div v-if="$store.state.activeTab === 'posts'" class="ds-card p-3 p-md-4">
          <div class="row g-2 mb-3">
            <div class="col-12 col-md-5">
              <input type="search" class="ds-input w-100" :value="$store.state.search" :placeholder="labels.searchPlaceholder" @input="onSearchInput">
            </div>
            <div class="col-6 col-md-3">
              <select class="ds-select w-100" :value="$store.state.statusFilter" @change="onStatusFilterChange">
                <option value="">[[ labels.allStatuses ]]</option>
                <option value="published">[[ labels.statusPublished ]]</option>
                <option value="draft">[[ labels.statusDraft ]]</option>
                <option value="scheduled">[[ labels.statusScheduled ]]</option>
                <option value="archived">[[ labels.statusArchived ]]</option>
              </select>
            </div>
            <div class="col-6 col-md-4">
              <select class="ds-select w-100" :value="$store.state.categoryFilter" @change="onCategoryFilterChange">
                <option value="">[[ labels.allCategories ]]</option>
                <option v-for="c in $store.state.categories" :key="c.id" :value="c.id">[[ c.name ]]</option>
              </select>
            </div>
          </div>

          <div v-if="$store.state.loading" class="py-3">
            <div class="ds-skeleton-line mb-2" style="height: 44px;"></div>
            <div class="ds-skeleton-line mb-2" style="height: 44px;"></div>
          </div>

          <div v-else-if="$store.state.posts.length === 0" class="text-center py-5">
            <p class="fw-semibold mb-1">[[ labels.emptyPosts ]]</p>
            <p class="text-muted small mb-3">[[ labels.emptyPostsDesc ]]</p>
            <button type="button" class="ds-btn ds-btn-primary ds-btn-sm" @click="openNewPost">[[ labels.newPost ]]</button>
          </div>

          <div v-else>
            <div class="table-responsive">
              <table class="ds-table w-100">
                <thead>
                  <tr>
                    <th>[[ labels.colTitle ]]</th>
                    <th>[[ labels.colCategory ]]</th>
                    <th>[[ labels.colStatus ]]</th>
                    <th>[[ labels.colStats ]]</th>
                    <th class="text-end">[[ labels.colActions ]]</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="p in $store.state.posts" :key="p.id">
                    <td>
                      <div class="fw-semibold">[[ p.title ]]</div>
                      <div class="small text-muted">/[[ p.slug ]] · [[ p.locale ]]</div>
                    </td>
                    <td><span class="ds-badge ds-badge-neutral">[[ p.category ? p.category.name : '—' ]]</span></td>
                    <td><span class="ds-badge" :class="statusBadgeClass(p.status)">[[ statusLabel(p.status) ]]</span></td>
                    <td class="small text-muted">[[ p.reading_time_min ]] min · [[ p.view_count ]] vues</td>
                    <td class="text-end">
                      <div class="d-inline-flex gap-1 flex-wrap justify-content-end">
                        <button type="button" class="ds-btn ds-btn-secondary ds-btn-xs" @click="editPost(p.id)">[[ labels.btnEdit ]]</button>
                        <button v-if="p.status !== 'published'" type="button" class="ds-btn ds-btn-primary ds-btn-xs" @click="togglePublish(p, 'published')">[[ labels.btnPublish ]]</button>
                        <button v-else type="button" class="ds-btn ds-btn-secondary ds-btn-xs" @click="togglePublish(p, 'draft')">[[ labels.btnUnpublish ]]</button>
                        <button type="button" class="ds-btn ds-btn-danger ds-btn-xs" @click="removePost(p.id)">[[ labels.btnDelete ]]</button>
                      </div>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
            <ds-pagination
              :page="$store.state.postsPage"
              :per-page="$store.state.postsPerPage"
              :total="$store.state.postsTotal"
              @page-change="onPostsPageChange($event.detail.page)"
              @per-page-change="onPostsPerPageChange($event.detail.perPage)"
            ></ds-pagination>
          </div>
        </div>

        <!-- VUE 2 : ÉDITEUR QUILL.JS -->
        <div v-if="$store.state.activeTab === 'editor'" class="row g-3">
          <div class="col-12 col-lg-8">
            <div class="ds-card p-3 p-md-4">
              <div class="mb-3">
                <label class="ds-label">[[ labels.fieldTitle ]] *</label>
                <input type="text" class="ds-input w-100" v-model="postForm.title">
              </div>
              <div class="row g-2 mb-3">
                <div class="col-12 col-md-8">
                  <label class="ds-label">[[ labels.fieldSlug ]]</label>
                  <input type="text" class="ds-input w-100" v-model="postForm.slug">
                </div>
                <div class="col-12 col-md-4">
                  <label class="ds-label">[[ labels.fieldLocale ]]</label>
                  <select class="ds-select w-100" v-model="postForm.locale">
                    <option value="fr">Français (fr)</option>
                    <option value="en">English (en)</option>
                  </select>
                </div>
              </div>
              <div class="mb-3">
                <label class="ds-label">[[ labels.fieldExcerpt ]]</label>
                <textarea class="ds-textarea w-100" rows="2" v-model="postForm.excerpt"></textarea>
              </div>
              <div class="mb-3">
                <label class="ds-label">[[ labels.fieldContent ]]</label>
                <div class="bl-quill-wrap">
                  <div id="melodi-blog-quill-editor"></div>
                </div>
              </div>
            </div>
          </div>

          <div class="col-12 col-lg-4">
            <div class="ds-card p-3 p-md-4 mb-3">
              <div class="mb-3">
                <label class="ds-label">[[ labels.fieldStatus ]]</label>
                <select class="ds-select w-100" v-model="postForm.status">
                  <option value="draft">[[ labels.statusDraft ]]</option>
                  <option value="published">[[ labels.statusPublished ]]</option>
                  <option value="scheduled">[[ labels.statusScheduled ]]</option>
                  <option value="archived">[[ labels.statusArchived ]]</option>
                </select>
              </div>
              <div class="mb-3">
                <label class="ds-label">[[ labels.fieldCategory ]]</label>
                <select class="ds-select w-100" v-model="postForm.category_id">
                  <option value="">—</option>
                  <option v-for="c in $store.state.categories" :key="c.id" :value="c.id">[[ c.name ]]</option>
                </select>
              </div>
              <div class="mb-3">
                <label class="ds-label">[[ labels.fieldTags ]]</label>
                <div class="d-flex flex-wrap gap-1">
                  <button
                    v-for="t in $store.state.tags"
                    :key="t.id"
                    type="button"
                    class="ds-btn ds-btn-xs"
                    :class="postForm.tag_ids.includes(t.id) ? 'ds-btn-primary' : 'ds-btn-secondary'"
                    @click="toggleTag(t.id)"
                  >[[ t.name ]]</button>
                </div>
              </div>
              <div class="mb-3">
                <label class="ds-label">[[ labels.fieldCoverUrl ]]</label>
                <input type="url" class="ds-input w-100" v-model="postForm.cover_url" placeholder="https://...">
              </div>
              <div class="d-flex flex-column gap-2 mb-3">
                <label class="d-flex align-items-center gap-2 small">
                  <input type="checkbox" v-model="postForm.is_featured"> [[ labels.fieldFeatured ]]
                </label>
                <label class="d-flex align-items-center gap-2 small">
                  <input type="checkbox" v-model="postForm.allow_comments"> [[ labels.fieldAllowComments ]]
                </label>
              </div>
              <div class="d-flex gap-2">
                <button type="button" class="ds-btn ds-btn-primary flex-grow-1" :disabled="$store.state.saving" @click="submitPost">
                  [[ labels.btnSave ]]
                </button>
                <button type="button" class="ds-btn ds-btn-secondary" @click="goTab('posts')">[[ labels.btnCancel ]]</button>
              </div>
            </div>

            <!-- Panneau SEO -->
            <div class="ds-card p-3 p-md-4">
              <h2 class="h6 fw-bold mb-3">[[ labels.sectionSeo ]]</h2>
              <div class="mb-2">
                <label class="ds-label">[[ labels.fieldSeoTitle ]]</label>
                <input type="text" class="ds-input w-100" v-model="postForm.seo_title">
              </div>
              <div class="mb-2">
                <label class="ds-label">[[ labels.fieldSeoDescription ]]</label>
                <textarea class="ds-textarea w-100" rows="2" v-model="postForm.seo_description"></textarea>
              </div>
              <div class="mb-2">
                <label class="ds-label">[[ labels.fieldSeoKeywords ]]</label>
                <input type="text" class="ds-input w-100" v-model="postForm.seo_keywords">
              </div>
              <div>
                <label class="ds-label">[[ labels.fieldOgImage ]]</label>
                <input type="url" class="ds-input w-100" v-model="postForm.og_image_url">
              </div>
            </div>
          </div>
        </div>

        <!-- VUE 3 : CATÉGORIES -->
        <div v-if="$store.state.activeTab === 'categories'" class="row g-3">
          <div class="col-12 col-lg-4">
            <div class="ds-card p-3 p-md-4">
              <h2 class="h6 fw-bold mb-3">[[ labels.newCategory ]]</h2>
              <div class="mb-2">
                <label class="ds-label">[[ labels.fieldName ]] *</label>
                <input type="text" class="ds-input w-100" v-model="catForm.name">
              </div>
              <div class="mb-2">
                <label class="ds-label">[[ labels.fieldSlug ]]</label>
                <input type="text" class="ds-input w-100" v-model="catForm.slug">
              </div>
              <div class="mb-2">
                <label class="ds-label">[[ labels.fieldDescription ]]</label>
                <textarea class="ds-textarea w-100" rows="2" v-model="catForm.description"></textarea>
              </div>
              <div class="mb-3">
                <label class="ds-label">[[ labels.fieldSortOrder ]]</label>
                <input type="number" class="ds-input w-100" v-model="catForm.sort_order">
              </div>
              <div class="d-flex gap-2">
                <button type="button" class="ds-btn ds-btn-primary ds-btn-sm flex-grow-1" @click="submitCategory">[[ labels.btnSave ]]</button>
                <button v-if="catForm.id" type="button" class="ds-btn ds-btn-secondary ds-btn-sm" @click="resetCatForm">[[ labels.btnCancel ]]</button>
              </div>
            </div>
          </div>
          <div class="col-12 col-lg-8">
            <div class="ds-card p-3 p-md-4">
              <div v-if="$store.state.categories.length === 0" class="text-center py-4 text-muted">[[ labels.emptyCategories ]]</div>
              <div v-else>
                <div class="table-responsive">
                  <table class="ds-table w-100">
                    <thead>
                      <tr>
                        <th>[[ labels.fieldName ]]</th>
                        <th>Slug</th>
                        <th class="text-end">[[ labels.colActions ]]</th>
                      </tr>
                    </thead>
                    <tbody>
                      <tr v-for="c in pagedCategories" :key="c.id">
                        <td class="fw-semibold">[[ c.name ]]</td>
                        <td class="small text-muted">/[[ c.slug ]]</td>
                        <td class="text-end">
                          <button type="button" class="ds-btn ds-btn-secondary ds-btn-xs me-1" @click="editCategory(c)">[[ labels.btnEdit ]]</button>
                          <button type="button" class="ds-btn ds-btn-danger ds-btn-xs" @click="removeCategory(c.id)">[[ labels.btnDelete ]]</button>
                        </td>
                      </tr>
                    </tbody>
                  </table>
                </div>
                <ds-pagination
                  :page="categoriesPage"
                  :per-page="categoriesPerPage"
                  :total="$store.state.categories.length"
                  @page-change="onCategoriesPageChange($event.detail.page)"
                  @per-page-change="onCategoriesPerPageChange($event.detail.perPage)"
                ></ds-pagination>
              </div>
            </div>
          </div>
        </div>

        <!-- VUE 4 : TAGS -->
        <div v-if="$store.state.activeTab === 'tags'" class="row g-3">
          <div class="col-12 col-lg-4">
            <div class="ds-card p-3 p-md-4">
              <h2 class="h6 fw-bold mb-3">[[ labels.newTag ]]</h2>
              <div class="mb-2">
                <label class="ds-label">[[ labels.fieldName ]] *</label>
                <input type="text" class="ds-input w-100" v-model="tagForm.name">
              </div>
              <div class="mb-2">
                <label class="ds-label">[[ labels.fieldSlug ]]</label>
                <input type="text" class="ds-input w-100" v-model="tagForm.slug">
              </div>
              <div class="mb-3">
                <label class="ds-label">[[ labels.fieldColor ]]</label>
                <input type="color" class="ds-input w-100" v-model="tagForm.color">
              </div>
              <div class="d-flex gap-2">
                <button type="button" class="ds-btn ds-btn-primary ds-btn-sm flex-grow-1" @click="submitTag">[[ labels.btnSave ]]</button>
                <button v-if="tagForm.id" type="button" class="ds-btn ds-btn-secondary ds-btn-sm" @click="resetTagForm">[[ labels.btnCancel ]]</button>
              </div>
            </div>
          </div>
          <div class="col-12 col-lg-8">
            <div class="ds-card p-3 p-md-4">
              <div v-if="$store.state.tags.length === 0" class="text-center py-4 text-muted">[[ labels.emptyTags ]]</div>
              <div v-else>
                <div class="d-flex flex-wrap gap-2">
                  <div v-for="t in pagedTags" :key="t.id" class="bl-tag-chip">
                    <span class="bl-tag-dot" :style="{ backgroundColor: t.color || '#4f46e5' }"></span>
                    <span>[[ t.name ]]</span>
                    <button type="button" class="ds-btn ds-btn-secondary ds-btn-xs" @click="editTag(t)">[[ labels.btnEdit ]]</button>
                    <button type="button" class="ds-btn ds-btn-danger ds-btn-xs" @click="removeTag(t.id)">✕</button>
                  </div>
                </div>
                <ds-pagination
                  :page="tagsPage"
                  :per-page="tagsPerPage"
                  :total="$store.state.tags.length"
                  @page-change="onTagsPageChange($event.detail.page)"
                  @per-page-change="onTagsPerPageChange($event.detail.perPage)"
                ></ds-pagination>
              </div>
            </div>
          </div>
        </div>

        <!-- VUE 5 : MODÉRATION COMMENTAIRES -->
        <div v-if="$store.state.activeTab === 'comments'" class="ds-card p-3 p-md-4">
          <div class="mb-3" style="max-width: 260px;">
            <select class="ds-select w-100" :value="$store.state.commentStatusFilter" @change="onCommentStatusChange">
              <option value="">[[ labels.allStatuses ]]</option>
              <option value="pending">[[ labels.commentPending ]]</option>
              <option value="approved">[[ labels.commentApproved ]]</option>
              <option value="rejected">[[ labels.commentRejected ]]</option>
              <option value="spam">[[ labels.commentSpam ]]</option>
            </select>
          </div>
          <div v-if="$store.state.comments.length === 0" class="text-center py-4 text-muted">[[ labels.emptyComments ]]</div>
          <div v-else>
            <div class="d-flex flex-column gap-2">
              <div v-for="cm in $store.state.comments" :key="cm.id" class="bl-comment-row">
                <div class="d-flex flex-column flex-md-row justify-content-between gap-2 mb-1">
                  <div>
                    <strong>[[ cm.author_name ]]</strong>
                    <span v-if="cm.author_email" class="small text-muted ms-1">([[ cm.author_email ]])</span>
                    <span class="small text-muted ms-2">→ [[ cm.post_title || cm.post_id ]]</span>
                  </div>
                  <span class="ds-badge" :class="commentBadgeClass(cm.status)">[[ cm.status ]]</span>
                </div>
                <p class="mb-2 small">[[ cm.content ]]</p>
                <div class="d-flex flex-wrap gap-1">
                  <button v-if="cm.status !== 'approved'" type="button" class="ds-btn ds-btn-primary ds-btn-xs" @click="modComment(cm.id, 'approved')">[[ labels.btnApprove ]]</button>
                  <button v-if="cm.status !== 'rejected'" type="button" class="ds-btn ds-btn-secondary ds-btn-xs" @click="modComment(cm.id, 'rejected')">[[ labels.btnReject ]]</button>
                  <button v-if="cm.status !== 'spam'" type="button" class="ds-btn ds-btn-secondary ds-btn-xs" @click="modComment(cm.id, 'spam')">[[ labels.btnSpam ]]</button>
                  <button type="button" class="ds-btn ds-btn-danger ds-btn-xs" @click="removeComment(cm.id)">[[ labels.btnDelete ]]</button>
                </div>
              </div>
            </div>
            <ds-pagination
              :page="$store.state.commentsPage"
              :per-page="$store.state.commentsPerPage"
              :total="$store.state.commentsTotal"
              @page-change="onCommentsPageChange($event.detail.page)"
              @per-page-change="onCommentsPerPageChange($event.detail.perPage)"
            ></ds-pagination>
          </div>
        </div>
      </div>
    `,
    methods: {
      icon(name: string, fill?: string) {
        return iconUrl(name, fill);
      },
      statusLabel(st: string) {
        const map: Record<string, string> = {
          draft: this.labels.statusDraft,
          scheduled: this.labels.statusScheduled,
          published: this.labels.statusPublished,
          archived: this.labels.statusArchived,
        };
        return map[st] || st;
      },
      statusBadgeClass(st: string) {
        if (st === 'published') return 'ds-badge-success';
        if (st === 'scheduled') return 'ds-badge-info';
        if (st === 'archived') return 'ds-badge-neutral';
        return 'ds-badge-warning';
      },
      commentBadgeClass(st: string) {
        if (st === 'approved') return 'ds-badge-success';
        if (st === 'pending') return 'ds-badge-warning';
        return 'ds-badge-danger';
      },
      initQuill() {
        nextTick(() => {
          const el = document.getElementById('melodi-blog-quill-editor');
          const QuillCtor = (window as any).Quill;
          if (!el || !QuillCtor) return;
          quillInstance = null;
          el.replaceChildren();
          const prevToolbar = el.previousElementSibling;
          if (prevToolbar && prevToolbar.classList.contains('ql-toolbar')) {
            prevToolbar.remove();
          }
          quillInstance = new QuillCtor(el, {
            theme: 'snow',
            modules: { toolbar: QUILL_TOOLBAR },
          });
          if (this.postForm.content_html) {
            quillInstance.root.innerHTML = this.postForm.content_html;
          }
          quillInstance.on('text-change', () => {
            if (!quillInstance) return;
            const html = quillInstance.root.innerHTML;
            this.postForm.content_html = html === '<p><br></p>' ? '' : html;
          });
        });
      },
      goTab(tab: string) {
        this.$store.commit('SET_TAB', tab);
        if (tab === 'comments') {
          this.$store.dispatch('fetchComments');
        }
        if (tab === 'editor') {
          this.initQuill();
        }
        try {
          this.$router.push(`/${tab}`);
        } catch (_e) {}
      },
      openNewPost() {
        this.postForm = emptyPostForm();
        this.goTab('editor');
      },
      async editPost(id: string) {
        const post = await this.$store.dispatch('fetchPostById', id);
        if (!post) return;
        this.postForm = {
          id: post.id,
          title: post.title || '',
          slug: post.slug || '',
          excerpt: post.excerpt || '',
          content_html: post.content_html || '',
          status: post.status || 'draft',
          category_id: post.category_id || '',
          tag_ids: Array.isArray(post.tag_ids) ? [...post.tag_ids] : [],
          locale: post.locale || 'fr',
          cover_url: post.cover_url || '',
          is_featured: Boolean(post.is_featured),
          allow_comments: post.allow_comments !== false,
          seo_title: post.seo_title || '',
          seo_description: post.seo_description || '',
          seo_keywords: post.seo_keywords || '',
          og_image_url: post.og_image_url || '',
        };
        this.goTab('editor');
      },
      toggleTag(tagId: string) {
        const idx = this.postForm.tag_ids.indexOf(tagId);
        if (idx >= 0) this.postForm.tag_ids.splice(idx, 1);
        else this.postForm.tag_ids.push(tagId);
      },
      async submitPost() {
        if (quillInstance) {
          const html = quillInstance.root.innerHTML;
          this.postForm.content_html = html === '<p><br></p>' ? '' : html;
        }
        const saved = await this.$store.dispatch('savePost', {
          id: this.postForm.id,
          payload: { ...this.postForm },
          successMessage: this.labels.savedSuccess,
        });
        if (saved) {
          this.goTab('posts');
        }
      },
      async togglePublish(p: any, status: string) {
        await this.$store.dispatch('setPostStatus', { id: p.id, status, successMessage: this.labels.savedSuccess });
      },
      async removePost(id: string) {
        if (!window.confirm(this.labels.confirmDelete)) return;
        await this.$store.dispatch('deletePost', { id, successMessage: this.labels.deletedSuccess });
      },
      onSearchInput(e: any) {
        this.$store.commit('SET_SEARCH', e.target.value);
        clearTimeout(searchTimer);
        searchTimer = setTimeout(() => this.$store.dispatch('fetchAll'), 250);
      },
      onStatusFilterChange(e: any) {
        this.$store.commit('SET_STATUS_FILTER', e.target.value);
        this.$store.dispatch('fetchAll');
      },
      onCategoryFilterChange(e: any) {
        this.$store.commit('SET_CATEGORY_FILTER', e.target.value);
        this.$store.dispatch('fetchAll');
      },
      onCommentStatusChange(e: any) {
        this.$store.commit('SET_COMMENT_STATUS_FILTER', e.target.value);
        this.$store.dispatch('fetchComments');
      },
      onPostsPageChange(page: number) {
        this.$store.commit('SET_POSTS_PAGE', page);
        this.$store.dispatch('fetchPosts');
      },
      onPostsPerPageChange(perPage: number) {
        this.$store.commit('SET_POSTS_PER_PAGE', perPage);
        this.$store.dispatch('fetchPosts');
      },
      onCategoriesPageChange(page: number) {
        this.categoriesPage = page;
      },
      onCategoriesPerPageChange(perPage: number) {
        this.categoriesPerPage = perPage;
        this.categoriesPage = 1;
      },
      onTagsPageChange(page: number) {
        this.tagsPage = page;
      },
      onTagsPerPageChange(perPage: number) {
        this.tagsPerPage = perPage;
        this.tagsPage = 1;
      },
      onCommentsPageChange(page: number) {
        this.$store.commit('SET_COMMENTS_PAGE', page);
        this.$store.dispatch('fetchComments');
      },
      onCommentsPerPageChange(perPage: number) {
        this.$store.commit('SET_COMMENTS_PER_PAGE', perPage);
        this.$store.dispatch('fetchComments');
      },
      editCategory(c: any) {
        this.catForm = { id: c.id, name: c.name, slug: c.slug, description: c.description || '', sort_order: c.sort_order || 0, is_active: c.is_active !== false };
      },
      resetCatForm() {
        this.catForm = { id: null, name: '', slug: '', description: '', sort_order: 0, is_active: true };
      },
      async submitCategory() {
        const ok = await this.$store.dispatch('saveCategory', {
          id: this.catForm.id,
          payload: { ...this.catForm },
          successMessage: this.labels.savedSuccess,
        });
        if (ok) this.resetCatForm();
      },
      async removeCategory(id: string) {
        if (!window.confirm(this.labels.confirmDelete)) return;
        await this.$store.dispatch('deleteCategory', { id, successMessage: this.labels.deletedSuccess });
      },
      editTag(t: any) {
        this.tagForm = { id: t.id, name: t.name, slug: t.slug, color: t.color || '#4f46e5' };
      },
      resetTagForm() {
        this.tagForm = { id: null, name: '', slug: '', color: '#4f46e5' };
      },
      async submitTag() {
        const ok = await this.$store.dispatch('saveTag', {
          id: this.tagForm.id,
          payload: { ...this.tagForm },
          successMessage: this.labels.savedSuccess,
        });
        if (ok) this.resetTagForm();
      },
      async removeTag(id: string) {
        if (!window.confirm(this.labels.confirmDelete)) return;
        await this.$store.dispatch('deleteTag', { id, successMessage: this.labels.deletedSuccess });
      },
      async modComment(id: string, status: string) {
        await this.$store.dispatch('moderateComment', { id, status, successMessage: this.labels.savedSuccess });
      },
      async removeComment(id: string) {
        if (!window.confirm(this.labels.confirmDelete)) return;
        await this.$store.dispatch('deleteComment', { id, successMessage: this.labels.deletedSuccess });
      },
      syncFromHash() {
        const hash = (window.location.hash || '#/posts').replace(/^#\/?/, '');
        const parts = hash.split('/').filter(Boolean);
        const tab = parts[0] || 'posts';
        if (tab === 'editor' && parts[1]) {
          this.editPost(parts[1]);
          return;
        }
        this.$store.commit('SET_TAB', tab);
        if (tab === 'editor') this.initQuill();
        if (tab === 'comments') this.$store.dispatch('fetchComments');
      },
    },
    mounted() {
      this.syncFromHash();
      this.$store.dispatch('fetchAll');
      window.addEventListener('hashchange', () => this.syncFromHash());
    },
  });

  app.use(store);
  app.use(router);
  app.mount('#melodi-blog-app');
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', mountBlogSpa);
} else {
  mountBlogSpa();
}
