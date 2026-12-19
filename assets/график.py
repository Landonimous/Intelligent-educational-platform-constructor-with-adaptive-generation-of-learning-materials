"""График по сводке расчёта. Зависимость matplotlib. Передать путь к Сводка.csv."""
from pathlib import Path
import matplotlib.pyplot as plt
import csv,sys
with open(sys.argv[1],encoding='utf-8-sig') as f:
 rows=list(csv.reader(f,delimiter=';'))[1:]
fig,axes=plt.subplots(1,2,figsize=(10,5.25))
fig.subplots_adjust(left=.085,right=.98,bottom=.24,top=.88,wspace=.25)
for j,ax in enumerate(axes):
 for row,style,color in zip(rows[j*3:j*3+3],['s--','^:','o-'],['#53566A','#A14800','#005BA8']):
  ax.plot([11,22,33],[float(i.replace(',','.')) for i in row[4:7]],style,lw=2.6,ms=8,color=color,label=row[1])
 ax.set_title(['Точная разметка','Сдвиг трудности +0,5'][j],fontsize=17,fontweight='bold',color='#102E4B')
 ax.set_xticks([11,22,33]);ax.set_yticks([.3,.4,.5,.6],['0,30','0,40','0,50','0,60'])
 ax.set_ylim(.3,.62);ax.set_xlim(9,35)
 ax.set_xlabel('Число ответов',fontsize=14);ax.tick_params(labelsize=13)
 ax.grid(axis='y',color='#C8D1DE')
 ax.spines[['top','right']].set_visible(False)
axes[0].set_ylabel('Средняя ошибка уровня',fontsize=14)
fig.legend(*axes[0].get_legend_handles_labels(),loc='lower center',ncol=3,fontsize=14,frameon=False)
fig.savefig(Path(__file__).with_name('error.png'),dpi=300,facecolor='white')

