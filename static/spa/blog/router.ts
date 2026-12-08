// @ts-nocheck
import { MelodiRouter } from '/static/base/melodiJS/index.js';

const EmptyView = { template: '<div></div>' };

export const router = new MelodiRouter({
  mode: 'hash',
  routes: [
    { path: '/', name: 'blog-root', component: EmptyView },
    { path: '/posts', name: 'blog-posts', component: EmptyView },
    { path: '/editor', name: 'blog-editor-new', component: EmptyView },
    { path: '/editor/:id', name: 'blog-editor-edit', component: EmptyView },
    { path: '/categories', name: 'blog-categories', component: EmptyView },
    { path: '/tags', name: 'blog-tags', component: EmptyView },
    { path: '/comments', name: 'blog-comments', component: EmptyView },
    { path: '*', name: 'blog-fallback', component: EmptyView },
  ],
});
