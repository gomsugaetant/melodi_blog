// @ts-nocheck
import { MelodiStore } from '/static/base/melodiJS/index.js';

const API_BASE = '/api/melodi_blog';

function unwrapData(res: any, fallback: any = []): any {
  if (!res) return fallback;
  if (typeof res === 'object' && 'data' in res && res.data !== undefined) return res.data;
  return res;
}

function extractError(err: any, fallback: string): string {
  return err?.data?.error?.message || err?.response?.error?.message || err?.message || fallback;
}

export const store = new MelodiStore({
  state: {
    activeTab: 'posts', // posts | editor | categories | tags | comments
    stats: {
      total_posts: 0,
      published_posts: 0,
      draft_posts: 0,
      categories: 0,
      tags: 0,
      pending_comments: 0,
      total_views: 0,
    },
    posts: [] as any[],
    categories: [] as any[],
    tags: [] as any[],
    comments: [] as any[],
    search: '',
    statusFilter: '',
    categoryFilter: '',
    commentStatusFilter: '',
    loading: false,
    saving: false,
    error: null as string | null,
  },

  mutations: {
    SET_TAB(state, tab: string) {
      state.activeTab = ['posts', 'editor', 'categories', 'tags', 'comments'].includes(tab) ? tab : 'posts';
    },
    SET_STATS(state, stats: any) {
      state.stats = {
        total_posts: Number(stats?.total_posts || 0),
        published_posts: Number(stats?.published_posts || 0),
        draft_posts: Number(stats?.draft_posts || 0),
        categories: Number(stats?.categories || 0),
        tags: Number(stats?.tags || 0),
        pending_comments: Number(stats?.pending_comments || 0),
        total_views: Number(stats?.total_views || 0),
      };
    },
    SET_POSTS(state, items: any[]) {
      state.posts = Array.isArray(items) ? items : [];
    },
    SET_CATEGORIES(state, items: any[]) {
      state.categories = Array.isArray(items) ? items : [];
    },
    SET_TAGS(state, items: any[]) {
      state.tags = Array.isArray(items) ? items : [];
    },
    SET_COMMENTS(state, items: any[]) {
      state.comments = Array.isArray(items) ? items : [];
    },
    SET_SEARCH(state, val: string) {
      state.search = val || '';
    },
    SET_STATUS_FILTER(state, val: string) {
      state.statusFilter = val || '';
    },
    SET_CATEGORY_FILTER(state, val: string) {
      state.categoryFilter = val || '';
    },
    SET_COMMENT_STATUS_FILTER(state, val: string) {
      state.commentStatusFilter = val || '';
    },
    SET_LOADING(state, flag: boolean) {
      state.loading = Boolean(flag);
    },
    SET_SAVING(state, flag: boolean) {
      state.saving = Boolean(flag);
    },
    SET_ERROR(state, err: string | null) {
      state.error = err;
    },
  },

  actions: {
    async fetchAll({ state, commit }: any) {
      const api = (window as any).melodi?.api;
      if (!api) return;
      commit('SET_LOADING', true);
      commit('SET_ERROR', null);
      try {
        const postParams = new URLSearchParams({ limit: '100' });
        if (state.search.trim()) postParams.set('search', state.search.trim());
        if (state.statusFilter) postParams.set('status', state.statusFilter);
        if (state.categoryFilter) postParams.set('category_id', state.categoryFilter);

        const [statsRes, postsRes, catsRes, tagsRes] = await Promise.all([
          api.get(`${API_BASE}/stats`, { notifyOnError: false }),
          api.get(`${API_BASE}/posts?${postParams.toString()}`, { notifyOnError: false }),
          api.get(`${API_BASE}/categories`, { notifyOnError: false }),
          api.get(`${API_BASE}/tags`, { notifyOnError: false }),
        ]);

        commit('SET_STATS', unwrapData(statsRes, {}));
        commit('SET_POSTS', unwrapData(postsRes, []));
        commit('SET_CATEGORIES', unwrapData(catsRes, []));
        commit('SET_TAGS', unwrapData(tagsRes, []));

        if (state.activeTab === 'comments') {
          const cParams = new URLSearchParams({ limit: '100' });
          if (state.commentStatusFilter) cParams.set('status', state.commentStatusFilter);
          const commRes = await api.get(`${API_BASE}/comments?${cParams.toString()}`, { notifyOnError: false });
          commit('SET_COMMENTS', unwrapData(commRes, []));
        }
      } catch (err: any) {
        commit('SET_ERROR', extractError(err, 'Erreur lors du chargement du blog.'));
      } finally {
        commit('SET_LOADING', false);
      }
    },

    async fetchComments({ state, commit }: any) {
      const api = (window as any).melodi?.api;
      if (!api) return;
      commit('SET_LOADING', true);
      try {
        const cParams = new URLSearchParams({ limit: '100' });
        if (state.commentStatusFilter) cParams.set('status', state.commentStatusFilter);
        const res = await api.get(`${API_BASE}/comments?${cParams.toString()}`, { notifyOnError: false });
        commit('SET_COMMENTS', unwrapData(res, []));
      } catch (err: any) {
        commit('SET_ERROR', extractError(err, 'Impossible de charger les commentaires.'));
      } finally {
        commit('SET_LOADING', false);
      }
    },

    async fetchPostById({ commit }: any, id: string) {
      const api = (window as any).melodi?.api;
      if (!api || !id) return null;
      try {
        const res = await api.get(`${API_BASE}/posts/${encodeURIComponent(id)}`, { notifyOnError: false });
        return unwrapData(res, null);
      } catch (err: any) {
        commit('SET_ERROR', extractError(err, 'Article introuvable.'));
        return null;
      }
    },

    async savePost({ commit, dispatch }: any, { id, payload, successMessage }: any) {
      const api = (window as any).melodi?.api;
      if (!api) return null;
      commit('SET_SAVING', true);
      commit('SET_ERROR', null);
      try {
        const res = id
          ? await api.put(`${API_BASE}/posts/${encodeURIComponent(id)}`, payload, { notifyOnSuccess: successMessage })
          : await api.post(`${API_BASE}/posts`, payload, { notifyOnSuccess: successMessage });
        await dispatch('fetchAll');
        return unwrapData(res, null);
      } catch (err: any) {
        commit('SET_ERROR', extractError(err, 'Enregistrement impossible.'));
        return null;
      } finally {
        commit('SET_SAVING', false);
      }
    },

    async setPostStatus({ commit, dispatch }: any, { id, status, successMessage }: any) {
      const api = (window as any).melodi?.api;
      if (!api) return false;
      try {
        await api.post(`${API_BASE}/posts/publish`, { post_id: id, status }, { notifyOnSuccess: successMessage });
        await dispatch('fetchAll');
        return true;
      } catch (err: any) {
        commit('SET_ERROR', extractError(err, 'Changement de statut impossible.'));
        return false;
      }
    },

    async deletePost({ commit, dispatch }: any, { id, successMessage }: any) {
      const api = (window as any).melodi?.api;
      if (!api) return false;
      try {
        await api.delete(`${API_BASE}/posts/${encodeURIComponent(id)}`, { notifyOnSuccess: successMessage });
        await dispatch('fetchAll');
        return true;
      } catch (err: any) {
        commit('SET_ERROR', extractError(err, 'Suppression impossible.'));
        return false;
      }
    },

    async saveCategory({ commit, dispatch }: any, { id, payload, successMessage }: any) {
      const api = (window as any).melodi?.api;
      if (!api) return false;
      commit('SET_SAVING', true);
      try {
        if (id) {
          await api.put(`${API_BASE}/categories/${encodeURIComponent(id)}`, payload, { notifyOnSuccess: successMessage });
        } else {
          await api.post(`${API_BASE}/categories`, payload, { notifyOnSuccess: successMessage });
        }
        await dispatch('fetchAll');
        return true;
      } catch (err: any) {
        commit('SET_ERROR', extractError(err, 'Enregistrement impossible.'));
        return false;
      } finally {
        commit('SET_SAVING', false);
      }
    },

    async deleteCategory({ commit, dispatch }: any, { id, successMessage }: any) {
      const api = (window as any).melodi?.api;
      if (!api) return false;
      try {
        await api.delete(`${API_BASE}/categories/${encodeURIComponent(id)}`, { notifyOnSuccess: successMessage });
        await dispatch('fetchAll');
        return true;
      } catch (err: any) {
        commit('SET_ERROR', extractError(err, 'Suppression impossible.'));
        return false;
      }
    },

    async saveTag({ commit, dispatch }: any, { id, payload, successMessage }: any) {
      const api = (window as any).melodi?.api;
      if (!api) return false;
      commit('SET_SAVING', true);
      try {
        if (id) {
          await api.put(`${API_BASE}/tags/${encodeURIComponent(id)}`, payload, { notifyOnSuccess: successMessage });
        } else {
          await api.post(`${API_BASE}/tags`, payload, { notifyOnSuccess: successMessage });
        }
        await dispatch('fetchAll');
        return true;
      } catch (err: any) {
        commit('SET_ERROR', extractError(err, 'Enregistrement impossible.'));
        return false;
      } finally {
        commit('SET_SAVING', false);
      }
    },

    async deleteTag({ commit, dispatch }: any, { id, successMessage }: any) {
      const api = (window as any).melodi?.api;
      if (!api) return false;
      try {
        await api.delete(`${API_BASE}/tags/${encodeURIComponent(id)}`, { notifyOnSuccess: successMessage });
        await dispatch('fetchAll');
        return true;
      } catch (err: any) {
        commit('SET_ERROR', extractError(err, 'Suppression impossible.'));
        return false;
      }
    },

    async moderateComment({ commit, dispatch }: any, { id, status, successMessage }: any) {
      const api = (window as any).melodi?.api;
      if (!api) return false;
      try {
        await api.post(`${API_BASE}/comments/moderate`, { comment_id: id, status }, { notifyOnSuccess: successMessage });
        await dispatch('fetchComments');
        await dispatch('fetchAll');
        return true;
      } catch (err: any) {
        commit('SET_ERROR', extractError(err, 'Modération impossible.'));
        return false;
      }
    },

    async deleteComment({ commit, dispatch }: any, { id, successMessage }: any) {
      const api = (window as any).melodi?.api;
      if (!api) return false;
      try {
        await api.delete(`${API_BASE}/comments/${encodeURIComponent(id)}`, { notifyOnSuccess: successMessage });
        await dispatch('fetchComments');
        await dispatch('fetchAll');
        return true;
      } catch (err: any) {
        commit('SET_ERROR', extractError(err, 'Suppression impossible.'));
        return false;
      }
    },
  },
});
