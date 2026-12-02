import { createRouter, createWebHistory } from 'vue-router'

import Overview from '@/views/Overview.vue'
import OpeningReadinessView from '@/views/OpeningReadinessView.vue'
import WorkbenchView from '@/views/WorkbenchView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'overview', component: Overview },
    // 开场准备凭据有专用办理视图，需排在通用模块动态路由之前。
    {
      path: '/opening-readiness',
      name: 'opening-readiness',
      component: OpeningReadinessView,
    },
    { path: '/:moduleKey', name: 'module', component: WorkbenchView, props: true },
  ],
})

export default router
