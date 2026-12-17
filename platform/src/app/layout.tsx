import './globals.css';
import Link from 'next/link';
import type { Metadata } from 'next';
export const metadata: Metadata = {title:'知新 · 企业入职助手',description:'Plan + Skill 可配置执行平台'};
export default function RootLayout({children}:{children:React.ReactNode}) { return <html lang="zh-CN"><body><aside className="sidebar"><div className="brand"><span className="brandmark">知</span><div><strong>知新 Onboard</strong><small>企业入职智能平台</small></div></div><div className="navlabel">工作空间</div><nav><Link href="/">◈　Agent 执行台</Link><Link href="/skills">◇　Skill 管理</Link><Link href="/tools">⌘　Tool 管理</Link><Link href="/logs">▤　执行日志</Link></nav><div className="sidefoot"><span className="dot"/> MVP 演示环境<br/><small>所有业务数据均为本地模拟</small></div></aside><main className="main">{children}</main></body></html> }
