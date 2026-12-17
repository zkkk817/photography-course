export interface CurriculumLesson {
  id: string;
  title: string;
  summary: string;
  mvp: boolean;
  published: boolean;
  stage: string;
}

export interface CurriculumStage {
  stage: string;
  title: string;
  shortTitle: string;
  goal: string;
  isElective?: boolean;
  lessons: CurriculumLesson[];
}

export const CURRICULUM_STAGES: CurriculumStage[] = [
  {
    stage: 'M0',
    title: 'M0 · 启蒙与器材认知',
    shortTitle: 'M0 启蒙',
    goal: '建立好照片判断标尺，理解相机/手机传感器差异与镜头透视语言',
    lessons: [
      {
        id: '0-1',
        title: '好照片三原则与系统学习地图',
        summary: '主题鲜明、主体突出、画面简洁与 5 步因果串联工作流',
        mvp: true,
        published: true,
        stage: 'M0',
      },
      {
        id: '0-2',
        title: '相机与手机的本质差异',
        summary: '传感器尺寸、画幅裁切系数、握持防抖姿势与物理极限',
        mvp: false,
        published: true,
        stage: 'M0',
      },
      {
        id: '0-3',
        title: '镜头语言与透视密码',
        summary: '广角/标准/中长焦视角差异与空间压缩感，定焦与变焦取舍',
        mvp: false,
        published: true,
        stage: 'M0',
      },
    ],
  },
  {
    stage: 'M1',
    title: 'M1 · 曝光与对焦基本功',
    shortTitle: 'M1 基本功',
    goal: '摆脱全自动，看懂直方图并建立拍前参数设置 SOP',
    lessons: [
      {
        id: '1-1',
        title: '曝光三角底层逻辑',
        summary: '光圈、快门、ISO 的进光联动、互易律与画质代价权衡',
        mvp: true,
        published: true,
        stage: 'M1',
      },
      {
        id: '1-2',
        title: '测光、曝光补偿与直方图',
        summary: '18% 中性灰原理、白加黑减与高光/阴影防溢出判读',
        mvp: true,
        published: true,
        stage: 'M1',
      },
      {
        id: '1-3',
        title: '对焦系统与景深控制',
        summary: 'AF-S / AF-C、人眼追踪、景深三要素与跑焦排查',
        mvp: true,
        published: true,
        stage: 'M1',
      },
      {
        id: '1-4',
        title: '白平衡、色温与 RAW 格式',
        summary: 'K 值与色调偏移控制，以及 RAW 无损宽容度优势',
        mvp: false,
        published: true,
        stage: 'M1',
      },
      {
        id: '1-5',
        title: '拍摄前参数设置 SOP（实战清单）',
        summary: 'A / S / M 档切换决策树与现场 10 秒定参数检查表',
        mvp: false,
        published: true,
        stage: 'M1',
      },
    ],
  },
  {
    stage: 'M2',
    title: 'M2 · 机位与构图思维',
    shortTitle: 'M2 构图',
    goal: '告别「到此一游」游客照，用机位与几何秩序组织画面',
    lessons: [
      {
        id: '2-1',
        title: '经典构图法则与视觉引导',
        summary: '三分法、引导线、框式与对称的适用场景与打破时机',
        mvp: true,
        published: true,
        stage: 'M2',
      },
      {
        id: '2-2',
        title: '机位高度、角度与透视控制',
        summary: '平拍/仰拍/俯拍情绪差异与「走近还是拉长焦」透视对比',
        mvp: true,
        published: true,
        stage: 'M2',
      },
      {
        id: '2-3',
        title: '空间层次与画面的「减法」',
        summary: '前景/中景/背景三层构建与留白清理杂乱背景',
        mvp: false,
        published: true,
        stage: 'M2',
      },
      {
        id: '2-4',
        title: '画面色彩关系与情绪基调',
        summary: '互补色、邻近色与冷暖对比在取景阶段的前置运用',
        mvp: false,
        published: true,
        stage: 'M2',
      },
    ],
  },
  {
    stage: 'M3',
    title: 'M3 · 光线与灯位控制',
    shortTitle: 'M3 用光',
    goal: '读懂自然光六要素并看懂经典人像与静物俯视灯位图',
    lessons: [
      {
        id: '3-1',
        title: '自然光六要素与时间美学',
        summary: '光强/光质/光向/色温/光比及黄金时刻、正午阴影应对',
        mvp: true,
        published: true,
        stage: 'M3',
      },
      {
        id: '3-2',
        title: '现场光与自然光控光工具',
        summary: '反光板、柔光屏、黑旗与窗户光改造恶劣环境光',
        mvp: false,
        published: true,
        stage: 'M3',
      },
      {
        id: '3-3',
        title: '人造光入门：机顶闪与离机闪',
        summary: 'TTL/手动输出、跳闪、高速同步与柔光附件对比',
        mvp: false,
        published: true,
        stage: 'M3',
      },
      {
        id: '3-4',
        title: '经典人像灯位图解与三点布光',
        summary: '主/辅/轮廓光职责与伦勃朗光、蝴蝶光、分割光灯位俯视图',
        mvp: true,
        published: true,
        stage: 'M3',
      },
      {
        id: '3-5',
        title: '静物与复杂材质布光法则',
        summary: '入射角=反射角，反光金属与透明玻璃黑边/白边布光',
        mvp: false,
        published: true,
        stage: 'M3',
      },
    ],
  },
  {
    stage: 'M4',
    title: 'M4 · 五大题材全流程实战',
    shortTitle: 'M4 实战',
    goal: '按「准备 → 参数 → 机位 → 光线 → 自检」打通人像风光街头静物纪实',
    lessons: [
      {
        id: '4-1',
        title: '人像前期策划与自然光实战',
        summary: '情绪板、服装配色、素人引导破冰与逆光发丝实拍 SOP',
        mvp: true,
        published: true,
        stage: 'M4',
      },
      {
        id: '4-2',
        title: '人像摄影（下）：夜景与棚拍实战',
        summary: '城市夜景人景平衡补光与室内单双灯棚拍流程',
        mvp: false,
        published: false,
        stage: 'M4',
      },
      {
        id: '4-3',
        title: '风光踩点规划与基础实战',
        summary: '日月方位踩点、三脚架慢门与超焦距前后景清晰实战',
        mvp: true,
        published: true,
        stage: 'M4',
      },
      {
        id: '4-4',
        title: '风光摄影（下）：滤镜与大光比',
        summary: 'CPL 消反光、ND 慢门流水与 AEB 包围曝光应对大光比',
        mvp: false,
        published: false,
        stage: 'M4',
      },
      {
        id: '4-5',
        title: '静物与美食摄影实战',
        summary: '桌面布景纹理、45°/90°机位与侧逆光激发食物食欲感',
        mvp: false,
        published: false,
        stage: 'M4',
      },
      {
        id: '4-6',
        title: '街头摄影（上）：隐蔽性与抓拍',
        summary: '28/35/50mm 焦段、估焦盲拍与街头肖像伦理边界',
        mvp: false,
        published: false,
        stage: 'M4',
      },
      {
        id: '4-7',
        title: '街头摄影（下）：光影与决定性瞬间',
        summary: '明暗切割、倒影剪影与黑白街头高反差影调控制',
        mvp: false,
        published: false,
        stage: 'M4',
      },
      {
        id: '4-8',
        title: '新闻与纪实摄影入门',
        summary: '现场五要素抓拍、3–9 张组图叙事弧线与纪实真实性红线',
        mvp: false,
        published: false,
        stage: 'M4',
      },
    ],
  },
  {
    stage: 'M5',
    title: 'M5 · 后期调色与 P 图思路',
    shortTitle: 'M5 后期',
    goal: '完成从选片、RAW 还原到色彩科学与作品集输出的前后期闭环',
    lessons: [
      {
        id: '5-1',
        title: '选片管理与 RAW 基础工作流',
        summary: '星级筛选、镜头校正与基础面板还原动态范围先后顺序',
        mvp: true,
        published: true,
        stage: 'M5',
      },
      {
        id: '5-2',
        title: '影调重塑与局部光影塑造',
        summary: 'RGB 曲线对比控制与渐变/AI 蒙版分区重新打光',
        mvp: false,
        published: false,
        stage: 'M5',
      },
      {
        id: '5-3',
        title: '色彩科学与风格化调色思路',
        summary: 'HSL、颜色分级冷暖分离与 4 大风格底层公式盲测校验',
        mvp: true,
        published: true,
        stage: 'M5',
      },
      {
        id: '5-4',
        title: 'Photoshop 进阶修图与 P 图实战',
        summary: '图层蒙版去杂物与高低频/中性灰人像质感保留',
        mvp: false,
        published: false,
        stage: 'M5',
      },
      {
        id: '5-5',
        title: '导出规范与作品集编排',
        summary: 'sRGB 防偏色、锐化分辨率设置与组图叙事编排',
        mvp: false,
        published: false,
        stage: 'M5',
      },
    ],
  },
  {
    stage: 'M6',
    title: 'M6 · 进阶选修（10 课专项）',
    shortTitle: 'M6 进阶',
    goal: '承接每周精选第 6 组 7 主题轮换池与国际摄影比赛投稿实务',
    isElective: true,
    lessons: [
      { id: '6-1', title: '景深合成与全景接片（风光极致画质）', summary: '多焦点堆栈与全景接片畸变拼接', mvp: false, published: false, stage: 'M6' },
      { id: '6-2', title: '星空、银河与城市车轨长曝实战', summary: '500 法则、对焦无穷远与赤道仪/多张降噪', mvp: false, published: false, stage: 'M6' },
      { id: '6-3', title: '亮度蒙版与大光比自然 HDR 合成', summary: '高光/暗部精细选区过渡，避免虚假 HDR 溢出', mvp: false, published: false, stage: 'M6' },
      { id: '6-4', title: '离机多灯创意人像与色片玩光', summary: 'CTO/CTB 色温片与冷暖双色轮廓布光', mvp: false, published: false, stage: 'M6' },
      { id: '6-5', title: '创意与观念摄影（多重曝光与极简抽象）', summary: '对接轮换池 0：多重曝光、极简与视觉观念表达', mvp: false, published: false, stage: 'M6' },
      { id: '6-6', title: '建筑与几何透视摄影', summary: '对接轮换池 1：移轴校正、几何线条与光影秩序', mvp: false, published: false, stage: 'M6' },
      { id: '6-7', title: '胶片摄影入门（机身、胶卷与测光）', summary: '对接轮换池 4：胶卷色彩倾向、颗粒与克制快门', mvp: false, published: false, stage: 'M6' },
      { id: '6-8', title: '航拍与无人机摄影实战', summary: '对接轮换池 5：上帝视角构图、飞行法规与慢门', mvp: false, published: false, stage: 'M6' },
      { id: '6-9', title: '微距摄影与生态观察', summary: '对接轮换池 6/2：放大倍率、极浅景深与生态抓拍', mvp: false, published: false, stage: 'M6' },
      { id: '6-10', title: '长期纪实专题、参赛投稿与版权实务', summary: '联动赛事日历，专题编排、英文图注与版权规范', mvp: false, published: false, stage: 'M6' },
    ],
  },
];

export const MVP_LESSONS: CurriculumLesson[] = CURRICULUM_STAGES.flatMap((s) =>
  s.lessons.filter((l) => l.mvp)
);

export const MVP_LESSON_IDS: string[] = MVP_LESSONS.map((l) => l.id);

export const PUBLISHED_LESSONS: CurriculumLesson[] = CURRICULUM_STAGES.flatMap((s) =>
  s.lessons.filter((l) => l.published)
);

export const PUBLISHED_LESSON_IDS: string[] = PUBLISHED_LESSONS.map((l) => l.id);

export const CORE_STAGE_COUNT = 30;
export const ELECTIVE_STAGE_COUNT = 10;

export function getLessonMeta(id: string): CurriculumLesson | undefined {
  for (const stage of CURRICULUM_STAGES) {
    const found = stage.lessons.find((l) => l.id === id);
    if (found) return found;
  }
  return undefined;
}
