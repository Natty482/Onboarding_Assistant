const {auditReply}=await import('../src/lib/risk.ts');
const facts={question:'我的 IT 联系人是谁？',employee:{employee_id:'E001'},contacts:[{name:'唐杰',email:'it@demo.example',business_phone:'分机 8002'}]};
const good=auditReply(facts,'请联系唐杰：it@demo.example。',{passed:true,risk_level:'low',issues:[],suggestions:[]});
const bad=auditReply(facts,'请联系唐杰：fake@demo.example。',{passed:true,risk_level:'low',issues:[],suggestions:[]});
if(!good.passed||bad.passed||!bad.issues.some(issue=>issue.includes('邮箱')))throw Error('事实风控检查失败');
console.log('联系人事实风控检查通过');
