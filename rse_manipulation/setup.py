from setuptools import find_packages, setup

package_name = 'rse_manipulation'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml', 'README.md']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='dfseifer',
    maintainer_email='dfseifer@unr.edu',
    description="Class code: commanding the RSE arm through MoveIt's MoveGroup action.",
    license='BSD-3-Clause',
    entry_points={
        'console_scripts': [
            'move_group_demo = rse_manipulation.move_group_demo:main',
        ],
    },
)
