"""Графики по сохранённым измерениям; вычисления сортировки не повторяются."""
from pathlib import Path
import csv
from decimal import Decimal,ROUND_HALF_UP
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
P=Path(__file__).parent;D=P/'изображения';D.mkdir(exist_ok=True)
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':12,'axes.spines.top':False,'axes.spines.right':False})
rows=list(csv.DictReader((P/'результаты/Измерения/Сводные результаты.csv').open(encoding='utf-8-sig')))
methods=[('memory','0','В памяти','#78929f'),('external','2','Слияние по 2','#294d68'),('external','8','Слияние по 8','#14869a')]
for field,ylabel,name in [('seconds_median','Медиана времени, с','Время сортировки.png'),('peak_rss_mib_max','Максимум измеренного RSS, МиБ','Память процесса.png')]:
 fig,ax=plt.subplots(figsize=(10,4.9));fig.patch.set_facecolor('white')
 for method,fan,label,color in methods:
  group=[r for r in rows if r['method']==method and r['fan_in']==fan]
  x=[int(r['n'])/1000 for r in group];y=[float(r[field]) for r in group]
  ax.plot(x,y,'o-',label=label,color=color,lw=2.4,ms=7)
  if field=='seconds_median' or method=='memory' or fan=='8':
   a,b=x[-1],y[-1];label_value=str(Decimal(str(b)).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)).replace('.',',');ax.annotate(label_value,(a,b),xytext=(0,10),textcoords='offset points',ha='center',fontsize=10)
 ax.set(xlabel='Количество записей, тыс.',ylabel=ylabel,xticks=[100,500,1000],ylim=(0,None));ax.margins(y=.2);ax.grid(axis='y',alpha=.2);ax.legend(loc='upper left');fig.tight_layout();fig.savefig(D/name,dpi=190);plt.close(fig)
fig,ax=plt.subplots(figsize=(10,4.6));ax.set_xlim(0,10);ax.set_ylim(0,4.6);ax.axis('off')
items=[(.2,3.3,2.7,'Входной CSV\nчтение по записи'),(3.65,3.3,2.7,'Серия до M записей\nстабильная сортировка'),(7.1,3.3,2.7,'Временные серии\nключ + номер + текст'),(7.1,1.1,2.7,'Слияние по k входов\nминимальная куча'),(3.65,1.1,2.7,'Единая серия\nудаление номера'),(.2,1.1,2.7,'Итоговый CSV\nпубликация нового имени')]
for x,y,w,label in items:
 ax.add_patch(FancyBboxPatch((x,y-.2),w,1.1,boxstyle='round,pad=.06',facecolor='#edf5f7',edgecolor='#168093',lw=1.5));ax.text(x+w/2,y+.35,label,ha='center',va='center',fontsize=11)
for a,b in [((2.95,3.65),(3.55,3.65)),((6.4,3.65),(7.0,3.65)),((8.45,3.0),(8.45,2.1)),((7.,1.45),(6.45,1.45)),((3.55,1.45),(2.95,1.45))]:ax.annotate('',xy=b,xytext=a,arrowprops={'arrowstyle':'->','lw':1.7,'color':'#294d68'})
ax.text(8.4,.25,'Повторять, пока серий > 1',ha='center',fontsize=10,color='#294d68');fig.tight_layout();fig.savefig(D/'Схема алгоритма.png',dpi=190);plt.close(fig)
print('Три рисунка сохранены')
