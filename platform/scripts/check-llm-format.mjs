process.env.LLM_API_KEY='test-key';
const {callSkill}=await import('../src/lib/llm.ts');
const skill=(id)=>({id,prompt:'仅作格式验证',model:null,temperature:0,max_tokens:100});
globalThis.fetch=async()=>({ok:true,json:async()=>({choices:[{message:{content:'请先领取办公电脑。'}}]})});
const text=await callSkill(skill('response'),{});
globalThis.fetch=async()=>({ok:true,json:async()=>({choices:[{message:{content:JSON.stringify({intent:'query_training',need_training_query:true})}}]})});
const structured=await callSkill(skill('structuring'),{});
if(text?.reply!=='请先领取办公电脑。'||structured?.intent!=='query_training')throw Error('Skill 输出格式处理失败');
console.log('LLM 文本与 JSON 输出格式检查通过');
