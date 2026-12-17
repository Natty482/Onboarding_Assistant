import type {Contact,Employee,Policy,Task,Training} from './store';

export type RiskResult={risk_level:'low'|'medium'|'high';passed:boolean;issues:string[];suggestions:string[];final_reply:string};
type Facts={question:string;employee?:Employee;tasks?:Task[];policies?:Policy[];contacts?:Contact[];trainings?:Training[]};
const sensitive=/薪酬|社保|公积金|劳动合同|绩效|身份证|银行卡|隐私/;
const guarantee=/保证.{0,12}(到账|缴纳|发放|转正)|一定.{0,12}(到账|缴纳|发放|转正)|百分之百.{0,12}(到账|缴纳|发放|转正)/;
export function auditReply(facts:Facts,candidate:unknown,modelResult?:unknown):RiskResult{
  const review=modelResult&&typeof modelResult==='object'&&!Array.isArray(modelResult)?modelResult as Partial<RiskResult>:{};
  const reply=typeof candidate==='string'?candidate.trim():'';
  const issues:string[]=[];
  const source=JSON.stringify({employee:facts.employee,tasks:facts.tasks,policies:facts.policies,contacts:facts.contacts,trainings:facts.trainings});
  if(!reply)issues.push('回复为空');
  for(const email of reply.match(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi)||[])if(!source.includes(email))issues.push(`未查询到邮箱：${email}`);
  for(const phone of reply.match(/(?:\+?86[- ]?)?1[3-9]\d{9}|0\d{2,3}-\d{7,8}/g)||[])if(!source.includes(phone))issues.push(`未查询到联系方式：${phone}`);
  for(const id of reply.match(/\bE\d{3}\b/g)||[])if(id!==facts.employee?.employee_id)issues.push(`不允许引用其他员工编号：${id}`);
  for(const date of reply.match(/\b20\d{2}-\d{2}-\d{2}\b/g)||[])if(!source.includes(date))issues.push(`未查询到日期：${date}`);
  for(const title of reply.matchAll(/《([^》]+)》/g))if(!facts.policies?.some(policy=>policy.name===title[1]))issues.push(`未查询到制度：${title[1]}`);
  if(guarantee.test(reply))issues.push('包含敏感事项的确定性承诺');
  if(/(System Prompt|API Key|Planner|Executor|Skill Prompt|Tool 调用)/i.test(reply))issues.push('包含内部执行或配置细节');
  if(/请假|考勤|报销|社保|公积金|试用期|福利|保密|信息安全/.test(facts.question)&&!facts.policies?.length&&!/暂未查询到相关制度|当前系统未查询到相关信息/.test(reply))issues.push('制度查询无结果，却未说明信息缺失');
  const modelIssues=Array.isArray(review.issues)?review.issues.filter((value):value is string=>typeof value==='string'):[];
  const passed=review.passed!==false&&issues.length===0;
  return {risk_level:issues.length?'high':sensitive.test(facts.question)?'medium':review.risk_level==='high'||review.risk_level==='medium'?'medium':'low',passed,issues:[...new Set([...modelIssues,...issues])],suggestions:issues.length?['仅使用已查询事实重写回复；缺失信息应明确说明。']:Array.isArray(review.suggestions)?review.suggestions:[],final_reply:passed?reply:'当前系统未查询到相关信息，请联系 HR 核实。'};
}
