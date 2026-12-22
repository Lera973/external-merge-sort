// CSV UTF-8: кавычки, запятые и переводы строк внутри полей.
export function parseCSV(text) {
  text = text.replace(/^\uFEFF/, '');
  const rows=[]; let row=[],field='',quoted=false,closed=false,started=false;
  for(let i=0;i<text.length;i++) {
    const c=text[i]; started=true;
    if(quoted) {
      if(c==='"') { if(text[i+1]==='"'){field+='"';i++;} else {quoted=false;closed=true;} }
      else field+=c;
    } else if(c===',') {row.push(field);field='';closed=false;}
    else if(c==='\r'||c==='\n') {row.push(field);rows.push(row);row=[];field='';closed=false;started=false;if(c==='\r'&&text[i+1]==='\n')i++;}
    else if(c==='"'&&!field&&!closed) quoted=true;
    else {if(closed||c==='"')throw Error('Неверные кавычки в CSV.');field+=c;}
    if(field.length>65536)throw Error('Слишком длинное поле CSV.');
  }
  if(quoted)throw Error('В CSV не закрыта кавычка.');
  if(started||row.length||field.length) {row.push(field);rows.push(row);}
  return rows;
}
export function csvText(rows){return '\uFEFF'+rows.map(r=>r.map(v=>{v=String(v);return /[",\r\n]/.test(v)?'"'+v.replaceAll('"','""')+'"':v;}).join(',')).join('\r\n')+'\r\n';}
export function sortingRows(text,source=0){
  const rows=parseCSV(text);
  if(JSON.stringify(rows.shift())!==JSON.stringify(['ключ','значение']))throw Error('Нужен заголовок CSV: ключ,значение');
  if(rows.length>50000)throw Error('Для браузерной демонстрации допускается до 50 000 записей.');
  return rows.map((r,i)=>{
    if(r.length!==2)throw Error(`Запись ${i+2}: нужны две колонки.`);
    if(!/^[+-]?\d+$/.test(r[0])||r[0].length>21)throw Error(`Запись ${i+2}: ключ должен быть целым числом.`);
    const key=BigInt(r[0]);
    if(key<-(2n**63n)||key>=2n**63n)throw Error(`Запись ${i+2}: ключ вне диапазона int64.`);
    if([...r[1]].length>4096)throw Error(`Запись ${i+2}: значение длиннее 4096 символов.`);
    return {key,value:r[1],order:i,source};
  });
}
const cmp=(a,b)=>a.key<b.key?-1:a.key>b.key?1:a.source-b.source||a.order-b.order;
class Heap {
  a=[];
  push(x){let i=this.a.push(x)-1;while(i){const p=(i-1)>>1;if(cmp(this.a[p].r,x.r)<=0)break;this.a[i]=this.a[p];i=p;}this.a[i]=x;}
  pop(){const first=this.a[0],last=this.a.pop();if(this.a.length){let i=0;while(i*2+1<this.a.length){let j=i*2+1;if(j+1<this.a.length&&cmp(this.a[j+1].r,this.a[j].r)<0)j++;if(cmp(last.r,this.a[j].r)<=0)break;this.a[i]=this.a[j];i=j;}this.a[i]=last;}return first;}
}
export function merge(runs){const heap=new Heap(),out=[];runs.forEach((a,s)=>{if(a.length)heap.push({r:a[0],s,i:0});});while(heap.a.length){const {r,s,i}=heap.pop();out.push(r);if(i+1<runs[s].length)heap.push({r:runs[s][i+1],s,i:i+1});}return out;}
export function sortRows(rows,m,k){
  if(!Number.isInteger(m)||m<1||m>250000||!Number.isInteger(k)||k<2||k>32)throw Error('M: 1–250 000; k: 2–32, только целые числа.');
  let runs=[];const stages=[];
  for(let i=0;i<rows.length;i+=m){const r=rows.slice(i,i+m).sort(cmp);runs.push(r);if(runs.length<=40)stages.push({kind:'run',name:`Серия ${runs.length}`,rows:r.length,keys:r.slice(0,20).map(v=>String(v.key))});}
  const initial=runs.length;let passes=0;
  while(runs.length>1){passes++;const next=[];for(let i=0;i<runs.length;i+=k){const g=runs.slice(i,i+k);next.push(g.length===1?g[0]:merge(g));}stages.push({kind:'pass',name:`Проход ${passes}`,inputs:runs.length,outputs:next.length});runs=next;}
  return {rows:runs[0]||[],initial,passes,stages};
}
export function mergeFiles(texts){
  if(texts.length<1||texts.length>32)throw Error('Выберите от 1 до 32 файлов.');
  const runs=texts.map((t,s)=>sortingRows(t,s));
  if(runs.reduce((n,r)=>n+r.length,0)>50000)throw Error('Допускается не более 50 000 записей суммарно.');
  runs.forEach((r,s)=>{for(let i=1;i<r.length;i++)if(r[i].key<r[i-1].key)throw Error(`Файл ${s+1} не отсортирован по возрастанию ключа.`);});
  return {rows:merge(runs),initial:runs.length,passes:runs.length>1?1:0,stages:[{kind:'pass',name:'Прямое слияние',inputs:runs.length,outputs:1}]};
}
export const FEATURES=['moisture','protein','impurity','density','storage_days','damage'];
export const CENTERS=[14,12,3,750,90,2], SCALES=[2,2,1,25,30,.6];
export const METHODS={scratch:'Обучение с нуля',aligned:'Согласованное предобучение',shifted:'Предобучение со сдвигом'};
export function normalize(x){if(x.length!==6)throw Error('Нужно шесть признаков.');return x.map((v,i)=>{if(!Number.isFinite(v))throw Error('Пропуски, NaN и бесконечность недопустимы.');const z=(v-CENTERS[i])/SCALES[i];if(z<-3-1e-10||z>3+1e-10)throw Error(`Признак ${FEATURES[i]} выходит за учебные границы.`);return z;});}
export function sigmoid(x){return x>=0?1/(1+Math.exp(-x)):Math.exp(x)/(1+Math.exp(x));}
export function probability(model,x){const z=normalize(x);return sigmoid(z.reduce((s,v,i)=>s+v*model.weights[i],model.bias));}
export function featureRows(text){const rows=parseCSV(text),names=rows.shift()||[];if(new Set(names).size!==names.length||!FEATURES.every(f=>names.includes(f)))throw Error('CSV должен содержать шесть обязательных столбцов без повторяющихся заголовков.');const ids=FEATURES.map(f=>names.indexOf(f));if(!rows.length)throw Error('В файле нет записей.');if(rows.length>50000)throw Error('Допускается до 50 000 строк.');return rows.map((r,i)=>{const x=ids.map(j=>{if(!r[j]?.trim())throw Error(`Запись ${i+2}: пустое число.`);if(!/^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$/.test(r[j].trim()))throw Error(`Запись ${i+2}: неверный формат числа.`);return Number(r[j]);});normalize(x);return x;});}
export function fit(base,x,y,steps){
  const model={weights:[...base.weights],bias:base.bias},z=x.map(normalize),history=[];
  for(let s=0;s<steps;s++){
    const grad=Array(6).fill(0);let gb=0,loss=0;
    z.forEach((r,i)=>{const a=r.reduce((v,k,j)=>v+k*model.weights[j],model.bias),err=sigmoid(a)-y[i];gb+=err;for(let j=0;j<6;j++)grad[j]+=r[j]*err;loss+=Math.max(a,0)+Math.log1p(Math.exp(-Math.abs(a)))-y[i]*a;});
    history.push(loss/z.length+.005*model.weights.reduce((a,w)=>a+w*w,0));
    for(let j=0;j<6;j++)model.weights[j]-=.2*(grad[j]/z.length+.01*model.weights[j]);model.bias-=.2*gb/z.length;
  }return {...model,history};
}
export function metrics(y,p){let tp=0,tn=0,fp=0,fn=0,ll=0,br=0;y.forEach((a,i)=>{const pred=p[i]>=.5;if(a&&pred)tp++;else if(!a&&!pred)tn++;else if(!a&&pred)fp++;else fn++;const q=Math.max(1e-15,Math.min(1-1e-15,p[i]));ll-=a*Math.log(q)+(1-a)*Math.log1p(-q);br+=(p[i]-a)**2;});return {accuracy:(tp+tn)/y.length,f1:2*tp/Math.max(2*tp+fp+fn,1),log_loss:ll/y.length,brier:br/y.length,tp,tn,fp,fn};}
export function compare(f,n,steps){if(![64,256,1024].includes(n)||![5,25,100].includes(steps))throw Error('Неизвестная конфигурация.');return Object.keys(METHODS).map(method=>{const model=fit(f.bases[method],f.train.x.slice(0,n),f.train.y.slice(0,n),steps);return {method,model,validation_log_loss:metrics(f.validation.y,f.validation.x.map(x=>probability(model,x))).log_loss,...metrics(f.test.y,f.test.x.map(x=>probability(model,x)))};});}
